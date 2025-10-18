#!/usr/bin/env python3
"""
Backfill Predictions Script

Generate historical predictions for past dates by simulating what predictions
would have been made at 2:00 AM each day using historical data.

Usage:
    python backfill_predictions.py --days 7
    python backfill_predictions.py --start-date 2025-10-11 --end-date 2025-10-18
    python backfill_predictions.py --days 7 --dry-run
"""

import os
import sys
import json
import logging
import argparse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Optional

import numpy as np
import pandas as pd
import boto3
import joblib
import onnxruntime as ort

# Add current directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from weather_data_reader import WeatherDataReader

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ONNXTemperaturePredictor:
    """Wrapper class for ONNX temperature prediction."""
    
    def __init__(self, onnx_model_path: str, scaler_path: str, seq_length: int):
        """Initialize the ONNX predictor."""
        self.seq_length = seq_length
        
        # Load ONNX model
        self.session = ort.InferenceSession(onnx_model_path)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        
        # Load scaler
        self.scaler = joblib.load(scaler_path)
        
        logger.info(f"✓ ONNX predictor initialized (seq_length={seq_length})")
    
    def predict(self, temperature_sequence: np.ndarray) -> float:
        """Predict next temperature given a sequence."""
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
        """Predict future temperatures recursively."""
        predictions = []
        current_sequence = list(initial_sequence)
        
        for _ in range(n_steps):
            next_pred = self.predict(current_sequence[-self.seq_length:])
            predictions.append(next_pred)
            current_sequence.append(next_pred)
        
        return np.array(predictions)


class PredictionBackfiller:
    """Handles backfilling predictions to S3 gold layer."""
    
    def __init__(
        self,
        bucket: str,
        gold_prefix: str = "gold",
        region: str = "us-west-2"
    ):
        """Initialize the backfiller."""
        self.bucket = bucket
        self.gold_prefix = gold_prefix.rstrip("/")
        self.s3_client = boto3.client('s3', region_name=region)
        
        logger.info(f"✓ Backfiller initialized (bucket={bucket}, prefix={gold_prefix})")
    
    def check_exists(self, prediction_timestamp: datetime) -> bool:
        """Check if predictions already exist for this timestamp."""
        ts_str = prediction_timestamp.strftime("%Y-%m-%dT%H-%M-%S") + "Z"
        date_str = prediction_timestamp.strftime("%Y-%m-%d")
        key = f"{self.gold_prefix}/{date_str}/{ts_str}.json"
        
        try:
            self.s3_client.head_object(Bucket=self.bucket, Key=key)
            return True
        except:
            return False
    
    def upload_predictions(
        self,
        predictions: List[Dict],
        prediction_timestamp: datetime,
        skip_existing: bool = True
    ) -> Optional[str]:
        """Upload predictions to S3 gold layer."""
        # Check if already exists
        if skip_existing and self.check_exists(prediction_timestamp):
            logger.info(f"  ⊘ Skipping {prediction_timestamp.date()} - already exists")
            return None
        
        # Format timestamp for S3 key
        ts_str = prediction_timestamp.strftime("%Y-%m-%dT%H-%M-%S") + "Z"
        date_str = prediction_timestamp.strftime("%Y-%m-%d")
        key = f"{self.gold_prefix}/{date_str}/{ts_str}.json"
        
        # Create prediction document
        document = {
            "prediction_timestamp": prediction_timestamp.isoformat().replace("+00:00", "Z"),
            "model_version": "lstm_v1_onnx",
            "prediction_horizon_hours": len(predictions),
            "predictions": predictions,
            "backfilled": True  # Mark as backfilled for tracking
        }
        
        # Upload to S3
        try:
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=json.dumps(document, indent=2).encode('utf-8'),
                ContentType='application/json'
            )
            logger.info(f"  ✓ Uploaded: s3://{self.bucket}/{key}")
            return key
        except Exception as e:
            logger.error(f"  ✗ Failed to upload: {e}")
            raise


def fetch_historical_data_for_date(
    reader: WeatherDataReader,
    target_date: datetime,
    lookback_hours: int = 48,
    min_required: int = 24
) -> Optional[pd.DataFrame]:
    """
    Fetch historical data for a specific date.
    
    Gets data from lookback_hours before target_date to ensure we have
    enough readings for the model.
    """
    # Calculate time window
    end_time = target_date
    start_time = end_time - timedelta(hours=lookback_hours)
    
    # Generate date strings to fetch
    dates_to_fetch = []
    current = start_time
    while current <= end_time:
        date_str = current.strftime("%Y-%m-%d")
        if date_str not in dates_to_fetch:
            dates_to_fetch.append(date_str)
        current += timedelta(days=1)
    
    logger.info(f"  Fetching data for dates: {dates_to_fetch}")
    
    try:
        # Fetch data using date range
        df = reader.get_readings_by_dates(dates_to_fetch, layer="silver")
        
        if df.empty:
            logger.warning(f"  ✗ No data found for {target_date.date()}")
            return None
        
        # Filter to time window and valid temperatures
        df = df[
            (df['timestamp'] >= start_time) &
            (df['timestamp'] <= end_time) &
            (df['temp_f'] > 40) &
            (df['temp_f'] < 120)
        ].copy()
        
        if len(df) < min_required:
            logger.warning(
                f"  ✗ Insufficient data: got {len(df)} readings, "
                f"need at least {min_required}"
            )
            return None
        
        logger.info(f"  ✓ Fetched {len(df)} valid readings")
        return df
        
    except Exception as e:
        logger.error(f"  ✗ Error fetching data: {e}")
        return None


def generate_predictions_for_date(
    predictor: ONNXTemperaturePredictor,
    historical_df: pd.DataFrame,
    target_timestamp: datetime,
    prediction_hours: int = 24
) -> List[Dict]:
    """Generate predictions for a specific date."""
    # Get the most recent sequence before target timestamp
    recent_data = historical_df[historical_df['timestamp'] <= target_timestamp]
    
    if len(recent_data) < predictor.seq_length:
        raise ValueError(
            f"Not enough data before {target_timestamp}: "
            f"got {len(recent_data)}, need {predictor.seq_length}"
        )
    
    recent_temps = recent_data['temp_f'].values[-predictor.seq_length:]
    
    logger.info(f"  Input sequence: {recent_temps[-5:].tolist()} (last 5)")
    
    # Generate predictions
    future_temps = predictor.predict_future(recent_temps, prediction_hours)
    
    # Create prediction entries with timestamps
    last_timestamp = recent_data['timestamp'].iloc[-1]
    predictions = []
    
    for i, temp in enumerate(future_temps, 1):
        pred_timestamp = last_timestamp + timedelta(hours=i)
        
        predictions.append({
            "hour_offset": i,
            "predicted_timestamp": pred_timestamp.isoformat().replace("+00:00", "Z"),
            "predicted_temp_f": round(float(temp), 2),
            "predicted_temp_c": round((float(temp) - 32) / 1.8, 2)
        })
    
    logger.info(
        f"  ✓ Generated {len(predictions)} predictions "
        f"(range: {predictions[0]['predicted_temp_f']:.1f}°F - "
        f"{predictions[-1]['predicted_temp_f']:.1f}°F)"
    )
    
    return predictions


def backfill_date(
    date: datetime,
    reader: WeatherDataReader,
    predictor: ONNXTemperaturePredictor,
    backfiller: PredictionBackfiller,
    skip_existing: bool = True,
    dry_run: bool = False
) -> bool:
    """Backfill predictions for a single date."""
    # Prediction timestamp: 2:00 AM UTC on the date
    prediction_timestamp = date.replace(hour=2, minute=0, second=0, microsecond=0)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"Processing: {prediction_timestamp.date()} at {prediction_timestamp.time()}")
    logger.info(f"{'='*60}")
    
    # Fetch historical data
    historical_df = fetch_historical_data_for_date(
        reader,
        prediction_timestamp,
        lookback_hours=48,
        min_required=predictor.seq_length
    )
    
    if historical_df is None:
        logger.warning(f"⊘ Skipping {date.date()} - insufficient data")
        return False
    
    try:
        # Generate predictions
        predictions = generate_predictions_for_date(
            predictor,
            historical_df,
            prediction_timestamp,
            prediction_hours=24
        )
        
        if dry_run:
            logger.info(f"  [DRY RUN] Would upload {len(predictions)} predictions")
            logger.info(f"  Sample: {predictions[0]}")
            return True
        
        # Upload to S3
        result = backfiller.upload_predictions(
            predictions,
            prediction_timestamp,
            skip_existing=skip_existing
        )
        
        return result is not None
        
    except Exception as e:
        logger.error(f"✗ Failed to process {date.date()}: {e}")
        import traceback
        traceback.print_exc()
        return False


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Backfill historical predictions to S3 gold layer'
    )
    
    # Date range options
    date_group = parser.add_mutually_exclusive_group(required=True)
    date_group.add_argument(
        '--days',
        type=int,
        help='Number of days to backfill (from today backwards)'
    )
    date_group.add_argument(
        '--date-range',
        nargs=2,
        metavar=('START', 'END'),
        help='Date range (YYYY-MM-DD format)'
    )
    
    # Options
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        default=True,
        help='Skip dates that already have predictions (default: True)'
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Overwrite existing predictions'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without actually uploading'
    )
    
    return parser.parse_args()


def main():
    """Main execution function."""
    args = parse_args()
    
    try:
        # Load configuration from environment
        bucket = os.getenv("S3_BUCKET", "manoa-raspi-weather")
        region = os.getenv("AWS_REGION", "us-west-2")
        silver_prefix = os.getenv("S3_SILVER_PREFIX", "silver")
        gold_prefix = os.getenv("S3_GOLD_PREFIX", "gold")
        
        # Model file paths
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
        
        # Determine date range
        if args.days:
            end_date = datetime.now(timezone.utc)
            start_date = end_date - timedelta(days=args.days - 1)
        else:
            start_date = datetime.strptime(args.date_range[0], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            end_date = datetime.strptime(args.date_range[1], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        
        # Generate list of dates to process
        dates = []
        current = start_date
        while current <= end_date:
            dates.append(current)
            current += timedelta(days=1)
        
        logger.info("=" * 60)
        logger.info("Backfill Predictions Job")
        logger.info("=" * 60)
        logger.info(f"Date range: {start_date.date()} to {end_date.date()}")
        logger.info(f"Total dates: {len(dates)}")
        logger.info(f"Bucket: {bucket}")
        logger.info(f"Gold prefix: {gold_prefix}")
        logger.info(f"Skip existing: {args.skip_existing and not args.force}")
        logger.info(f"Dry run: {args.dry_run}")
        logger.info("=" * 60)
        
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
        
        backfiller = PredictionBackfiller(
            bucket=bucket,
            gold_prefix=gold_prefix,
            region=region
        )
        
        # Process each date
        success_count = 0
        skip_count = 0
        fail_count = 0
        
        for date in dates:
            result = backfill_date(
                date,
                reader,
                predictor,
                backfiller,
                skip_existing=(args.skip_existing and not args.force),
                dry_run=args.dry_run
            )
            
            if result is None:
                skip_count += 1
            elif result:
                success_count += 1
            else:
                fail_count += 1
        
        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("Backfill Summary")
        logger.info("=" * 60)
        logger.info(f"Total dates: {len(dates)}")
        logger.info(f"Successful: {success_count}")
        logger.info(f"Skipped: {skip_count}")
        logger.info(f"Failed: {fail_count}")
        logger.info("=" * 60)
        
        if args.dry_run:
            logger.info("\n[DRY RUN] No changes were made to S3")
        elif success_count > 0:
            logger.info(f"\n✓ Successfully backfilled {success_count} date(s)")
        
        return 0 if fail_count == 0 else 1
        
    except Exception as e:
        logger.error("=" * 60)
        logger.error(f"✗ Backfill job failed: {e}")
        logger.error("=" * 60)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

