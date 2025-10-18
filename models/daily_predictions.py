#!/usr/bin/env python3
"""
Daily Weather Predictions Script

This script runs daily to generate temperature predictions using the ONNX model.
Predictions are saved to S3 gold layer with timestamps.

Usage:
    python daily_predictions.py
    
Environment variables required:
    AWS_ACCESS_KEY_ID
    AWS_SECRET_ACCESS_KEY
    AWS_REGION (default: us-west-2)
    S3_BUCKET (default: manoa-raspi-weather)
"""

import os
import sys
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Optional

import numpy as np
import pandas as pd
import boto3
import joblib
import onnxruntime as ort

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.weather_data_reader import WeatherDataReader

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ONNXTemperaturePredictor:
    """Wrapper class for ONNX temperature prediction."""
    
    def __init__(self, onnx_model_path: str, scaler_path: str, seq_length: int):
        """
        Initialize the ONNX predictor.
        
        Args:
            onnx_model_path: Path to ONNX model file
            scaler_path: Path to scaler pickle file
            seq_length: Required sequence length
        """
        self.seq_length = seq_length
        
        # Load ONNX model
        self.session = ort.InferenceSession(onnx_model_path)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        
        # Load scaler
        self.scaler = joblib.load(scaler_path)
        
        logger.info(f"✓ ONNX predictor initialized")
        logger.info(f"  Model: {onnx_model_path}")
        logger.info(f"  Sequence length: {seq_length}")
    
    def predict(self, temperature_sequence: np.ndarray) -> float:
        """
        Predict next temperature given a sequence.
        
        Args:
            temperature_sequence: Array of recent temperatures (unscaled)
        
        Returns:
            Predicted temperature (unscaled)
        """
        # Validate input
        if len(temperature_sequence) != self.seq_length:
            raise ValueError(
                f"Expected sequence length {self.seq_length}, "
                f"got {len(temperature_sequence)}"
            )
        
        # Prepare input
        temp_array = np.array(temperature_sequence).reshape(-1, 1)
        temp_scaled = self.scaler.transform(temp_array)
        input_data = temp_scaled.reshape(1, self.seq_length, 1).astype(np.float32)
        
        # Run inference
        output = self.session.run([self.output_name], {self.input_name: input_data})[0]
        
        # Convert back to original scale
        prediction = self.scaler.inverse_transform(output)[0][0]
        
        return float(prediction)
    
    def predict_future(self, initial_sequence: np.ndarray, n_steps: int) -> np.ndarray:
        """
        Predict future temperatures recursively.
        
        Args:
            initial_sequence: Starting temperature sequence (unscaled)
            n_steps: Number of future steps to predict
        
        Returns:
            Array of predicted temperatures (unscaled)
        """
        predictions = []
        current_sequence = list(initial_sequence)
        
        for _ in range(n_steps):
            # Predict next value
            next_pred = self.predict(current_sequence[-self.seq_length:])
            predictions.append(next_pred)
            
            # Update sequence
            current_sequence.append(next_pred)
        
        return np.array(predictions)


class PredictionUploader:
    """Handles uploading predictions to S3 gold layer."""
    
    def __init__(
        self,
        bucket: str,
        gold_prefix: str = "gold",
        region: str = "us-west-2"
    ):
        """
        Initialize the prediction uploader.
        
        Args:
            bucket: S3 bucket name
            gold_prefix: Prefix for gold layer (default: "gold")
            region: AWS region (default: "us-west-2")
        """
        self.bucket = bucket
        self.gold_prefix = gold_prefix.rstrip("/")
        self.s3_client = boto3.client('s3', region_name=region)
        
        logger.info(f"✓ Prediction uploader initialized")
        logger.info(f"  Bucket: {bucket}")
        logger.info(f"  Gold prefix: {gold_prefix}")
    
    def upload_predictions(
        self,
        predictions: List[Dict],
        base_timestamp: datetime
    ) -> str:
        """
        Upload predictions to S3 gold layer.
        
        Args:
            predictions: List of prediction dictionaries
            base_timestamp: Timestamp when predictions were made
        
        Returns:
            S3 key where predictions were uploaded
        """
        # Format timestamp for S3 key (replace colons with hyphens)
        ts_str = base_timestamp.strftime("%Y-%m-%dT%H-%M-%S") + "Z"
        date_str = base_timestamp.strftime("%Y-%m-%d")
        
        # Create S3 key: gold/YYYY-MM-DD/YYYY-MM-DDTHH-MM-SSZ.json
        key = f"{self.gold_prefix}/{date_str}/{ts_str}.json"
        
        # Create prediction document
        document = {
            "prediction_timestamp": base_timestamp.isoformat().replace("+00:00", "Z"),
            "model_version": "lstm_v1_onnx",
            "prediction_horizon_hours": len(predictions),
            "predictions": predictions
        }
        
        # Upload to S3
        try:
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=json.dumps(document, indent=2).encode('utf-8'),
                ContentType='application/json'
            )
            logger.info(f"✓ Predictions uploaded to s3://{self.bucket}/{key}")
            return key
        except Exception as e:
            logger.error(f"✗ Failed to upload predictions: {e}")
            raise


def fetch_historical_data(
    reader: WeatherDataReader,
    hours: int = 24,
    min_required: Optional[int] = None
) -> pd.DataFrame:
    """
    Fetch historical temperature data from S3.
    
    Args:
        reader: WeatherDataReader instance
        hours: Number of hours to look back
        min_required: Minimum number of readings required (defaults to hours)
    
    Returns:
        DataFrame with historical readings
    
    Raises:
        ValueError: If insufficient data available
    """
    min_required = min_required or hours
    
    logger.info(f"Fetching {hours}h of historical data from S3...")
    df = reader.get_readings(hours=hours, layer="silver")
    
    if df.empty:
        raise ValueError("No historical data available")
    
    # Filter valid temperature readings
    df_clean = df[(df['temp_f'] > 40) & (df['temp_f'] < 120)].copy()
    
    if len(df_clean) < min_required:
        raise ValueError(
            f"Insufficient data: got {len(df_clean)} readings, "
            f"need at least {min_required}"
        )
    
    logger.info(f"✓ Fetched {len(df_clean)} valid readings")
    return df_clean


def generate_predictions(
    predictor: ONNXTemperaturePredictor,
    historical_df: pd.DataFrame,
    prediction_hours: int = 24
) -> List[Dict]:
    """
    Generate temperature predictions.
    
    Args:
        predictor: ONNXTemperaturePredictor instance
        historical_df: DataFrame with historical temperature data
        prediction_hours: Number of hours to predict
    
    Returns:
        List of prediction dictionaries with timestamps and temperatures
    """
    # Get the most recent sequence of temperatures
    recent_temps = historical_df['temp_f'].values[-predictor.seq_length:]
    
    logger.info(f"Generating predictions for next {prediction_hours} hours...")
    logger.info(f"Input sequence (last 5): {recent_temps[-5:]}")
    
    # Generate predictions
    future_temps = predictor.predict_future(recent_temps, prediction_hours)
    
    # Create prediction entries with timestamps
    last_timestamp = pd.to_datetime(historical_df['ts'].iloc[-1])
    predictions = []
    
    for i, temp in enumerate(future_temps, 1):
        # Calculate timestamp for this prediction (1 hour intervals)
        pred_timestamp = last_timestamp + timedelta(hours=i)
        
        predictions.append({
            "hour_offset": i,
            "predicted_timestamp": pred_timestamp.isoformat().replace("+00:00", "Z"),
            "predicted_temp_f": round(float(temp), 2),
            "predicted_temp_c": round((float(temp) - 32) / 1.8, 2)
        })
    
    logger.info(f"✓ Generated {len(predictions)} predictions")
    logger.info(f"  First prediction: {predictions[0]['predicted_temp_f']:.2f}°F")
    logger.info(f"  Last prediction: {predictions[-1]['predicted_temp_f']:.2f}°F")
    
    return predictions


def main():
    """Main execution function."""
    try:
        # Load configuration from environment
        bucket = os.getenv("S3_BUCKET", "manoa-raspi-weather")
        region = os.getenv("AWS_REGION", "us-west-2")
        silver_prefix = os.getenv("S3_SILVER_PREFIX", "silver")
        gold_prefix = os.getenv("S3_GOLD_PREFIX", "gold")
        
        # Model file paths (relative to this script)
        script_dir = Path(__file__).parent
        onnx_model_path = script_dir / "lstm_temperature_model.onnx"
        scaler_path = script_dir / "temperature_scaler.pkl"
        config_path = script_dir / "deployment_config.json"
        
        # Verify files exist
        if not onnx_model_path.exists():
            raise FileNotFoundError(f"ONNX model not found: {onnx_model_path}")
        if not scaler_path.exists():
            raise FileNotFoundError(f"Scaler not found: {scaler_path}")
        
        # Load model configuration
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        seq_length = config['seq_length']
        
        logger.info("=" * 60)
        logger.info("Starting Daily Weather Prediction Job")
        logger.info("=" * 60)
        logger.info(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
        logger.info(f"Bucket: {bucket}")
        logger.info(f"Region: {region}")
        
        # Initialize components
        reader = WeatherDataReader(
            bucket=bucket,
            silver_prefix=silver_prefix,
            region=region
        )
        
        predictor = ONNXTemperaturePredictor(
            onnx_model_path=str(onnx_model_path),
            scaler_path=str(scaler_path),
            seq_length=seq_length
        )
        
        uploader = PredictionUploader(
            bucket=bucket,
            gold_prefix=gold_prefix,
            region=region
        )
        
        # Fetch historical data (need at least seq_length readings)
        # Fetch extra to ensure we have enough after filtering
        historical_df = fetch_historical_data(
            reader,
            hours=48,
            min_required=seq_length
        )
        
        # Generate predictions for next 24 hours
        predictions = generate_predictions(
            predictor,
            historical_df,
            prediction_hours=24
        )
        
        # Upload to S3
        prediction_timestamp = datetime.now(timezone.utc)
        s3_key = uploader.upload_predictions(predictions, prediction_timestamp)
        
        logger.info("=" * 60)
        logger.info("✓ Prediction job completed successfully!")
        logger.info(f"  Predictions saved to: s3://{bucket}/{s3_key}")
        logger.info("=" * 60)
        
        return 0
        
    except Exception as e:
        logger.error("=" * 60)
        logger.error(f"✗ Prediction job failed: {e}")
        logger.error("=" * 60)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

