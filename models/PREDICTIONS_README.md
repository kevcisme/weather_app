# Daily Weather Predictions System

This system automatically generates weather predictions using the ONNX LSTM model and saves them to S3.

## Overview

The prediction system consists of:

- **`daily_predictions.py`**: Main script that runs inference and saves predictions
- **`run_predictions.sh`**: Wrapper script for cron execution with environment handling
- **`requirements-predictions.txt`**: Python dependencies
- **`daily_predictions.cron`**: Example cron configuration

## Architecture

```
┌─────────────────────┐
│  Scheduled Job      │
│  (Cron: 2:00 AM)    │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ daily_predictions.py│
└──────────┬──────────┘
           │
           ├──► Load ONNX Model
           │    (lstm_temperature_model.onnx)
           │
           ├──► Fetch Historical Data
           │    (S3 Silver Layer: last 24h)
           │
           ├──► Run Inference
           │    (Predict next 24 hours)
           │
           └──► Save Predictions
                (S3 Gold Layer)
```

## Data Layers

- **Bronze Layer** (`samples/`): Raw sensor readings
- **Silver Layer** (`silver/`): Enriched readings with calculated metrics
- **Gold Layer** (`gold/`): ML predictions and analytics (NEW)

## Gold Layer Format

Predictions are saved as JSON files with the following structure:

```json
{
  "prediction_timestamp": "2025-10-18T02:00:00Z",
  "model_version": "lstm_v1_onnx",
  "prediction_horizon_hours": 24,
  "predictions": [
    {
      "hour_offset": 1,
      "predicted_timestamp": "2025-10-18T03:00:00Z",
      "predicted_temp_f": 72.45,
      "predicted_temp_c": 22.47
    },
    {
      "hour_offset": 2,
      "predicted_timestamp": "2025-10-18T04:00:00Z",
      "predicted_temp_f": 71.32,
      "predicted_temp_c": 21.84
    }
    // ... 22 more hours
  ]
}
```

### S3 Path Structure

```
s3://manoa-raspi-weather/gold/
├── 2025-10-18/
│   ├── 2025-10-18T02-00-00Z.json  # Predictions made at 2:00 AM
│   ├── 2025-10-18T14-00-00Z.json  # Optional: mid-day update
│   └── ...
├── 2025-10-19/
│   └── ...
```

## Setup Instructions

### 1. Install Dependencies

```bash
cd models
pip install -r requirements-predictions.txt
```

### 2. Verify Model Files

Ensure these files exist in the `models/` directory:
- `lstm_temperature_model.onnx`
- `temperature_scaler.pkl`
- `deployment_config.json`

### 3. Configure Environment Variables

Create a `.env` file in the `models/` directory or use the backend's `.env`:

```bash
# AWS Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=us-west-2

# S3 Configuration
S3_BUCKET=manoa-raspi-weather
S3_SILVER_PREFIX=silver
S3_GOLD_PREFIX=gold
```

### 4. Test the Script

Run manually to verify everything works:

```bash
cd models
python daily_predictions.py
```

You should see output like:
```
============================================================
Starting Daily Weather Prediction Job
============================================================
2025-10-18 02:00:00,123 - INFO - ✓ ONNX predictor initialized
2025-10-18 02:00:00,456 - INFO - Fetching 48h of historical data from S3...
2025-10-18 02:00:00,789 - INFO - ✓ Fetched 192 valid readings
2025-10-18 02:00:01,012 - INFO - Generating predictions for next 24 hours...
2025-10-18 02:00:01,345 - INFO - ✓ Generated 24 predictions
2025-10-18 02:00:01,678 - INFO - ✓ Predictions uploaded to s3://...
============================================================
✓ Prediction job completed successfully!
============================================================
```

### 5. Set Up Automated Scheduling

#### Option A: Using the Wrapper Script (Recommended)

1. Make the wrapper script executable:
   ```bash
   chmod +x run_predictions.sh
   ```

2. Edit your crontab:
   ```bash
   crontab -e
   ```

3. Add this line (adjust paths):
   ```cron
   0 2 * * * /path/to/weather_app/models/run_predictions.sh
   ```

#### Option B: Direct Python Execution

If you prefer not to use the wrapper:

```cron
0 2 * * * cd /path/to/weather_app/models && /path/to/python3 daily_predictions.py >> /var/log/weather_predictions.log 2>&1
```

#### Option C: Using Systemd Timer (Linux)

Create a systemd service and timer for more control:

1. Create `/etc/systemd/system/weather-predictions.service`:
   ```ini
   [Unit]
   Description=Daily Weather Predictions
   
   [Service]
   Type=oneshot
   User=your_user
   WorkingDirectory=/path/to/weather_app/models
   EnvironmentFile=/path/to/weather_app/models/.env
   ExecStart=/usr/bin/python3 daily_predictions.py
   StandardOutput=journal
   StandardError=journal
   ```

2. Create `/etc/systemd/system/weather-predictions.timer`:
   ```ini
   [Unit]
   Description=Daily Weather Predictions Timer
   
   [Timer]
   OnCalendar=*-*-* 02:00:00
   Persistent=true
   
   [Install]
   WantedBy=timers.target
   ```

3. Enable and start:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable weather-predictions.timer
   sudo systemctl start weather-predictions.timer
   ```

4. Check status:
   ```bash
   sudo systemctl status weather-predictions.timer
   sudo systemctl list-timers
   ```

## Monitoring and Logs

### View Logs

**Using the wrapper script:**
```bash
ls -lh models/logs/
tail -f models/logs/predictions_*.log
```

**Using systemd:**
```bash
journalctl -u weather-predictions.service -f
```

**Using cron logs:**
```bash
grep CRON /var/log/syslog
```

### Verify Predictions in S3

```bash
# List recent predictions
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive

# Download a prediction file
aws s3 cp s3://manoa-raspi-weather/gold/2025-10-18/2025-10-18T02-00-00Z.json -
```

### Check Prediction Accuracy

You can create a script to compare predictions with actual values:

```python
# Compare predictions with actual temperatures
from weather_data_reader import WeatherDataReader
import json
import boto3

# Load prediction
s3 = boto3.client('s3')
pred_obj = s3.get_object(Bucket='manoa-raspi-weather', Key='gold/2025-10-18/2025-10-18T02-00-00Z.json')
predictions = json.loads(pred_obj['Body'].read())

# Load actual data
reader = WeatherDataReader(bucket='manoa-raspi-weather')
actual_df = reader.get_readings_by_date_range('2025-10-18', '2025-10-19', layer='silver')

# Compare...
```

## Troubleshooting

### Issue: "No historical data available"

**Solution:** Verify the silver layer has recent data:
```bash
aws s3 ls s3://manoa-raspi-weather/silver/$(date +%Y-%m-%d)/
```

### Issue: "ONNX model not found"

**Solution:** Ensure model files are in the correct location:
```bash
ls -lh models/*.onnx models/*.pkl
```

### Issue: "Insufficient data: got X readings, need at least 24"

**Solution:** The model needs at least 24 readings. Check:
1. Data collection is running: `systemctl status weather.service`
2. Readings are being uploaded to S3
3. Increase the `hours` parameter in `fetch_historical_data()` if readings are sparse

### Issue: AWS credentials not found

**Solution:** Ensure environment variables are set:
```bash
# Test manually
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
python daily_predictions.py
```

For cron jobs, make sure the wrapper script loads `.env` or set variables in crontab.

## Performance

- **Inference time:** ~0.1ms per prediction (using ONNX)
- **Total execution time:** ~5-10 seconds (mostly S3 I/O)
- **Model size:** ~0.12 MB
- **Memory usage:** ~50 MB

## Future Enhancements

- [ ] Add confidence intervals to predictions
- [ ] Support for multiple models (ensemble)
- [ ] Real-time prediction updates (not just daily)
- [ ] Prediction accuracy monitoring dashboard
- [ ] Email/Slack notifications on job completion
- [ ] Retry logic for transient failures
- [ ] Multi-variable predictions (humidity, pressure)

## Model Information

- **Model Type:** LSTM (2-layer, 64→32 hidden units)
- **Input:** 24 hours of temperature history
- **Output:** Next 24 hours of temperature predictions
- **Training Metrics:**
  - RMSE: 1.04°F
  - MAE: 0.59°F
  - R²: 0.80

For model retraining, see `lstm_pytorch.ipynb` and `export_lstm_to_onnx.ipynb`.

## Support

For issues or questions:
1. Check logs for error messages
2. Verify AWS credentials and permissions
3. Ensure S3 bucket has proper IAM policies
4. Review model files and dependencies

---

Last updated: October 18, 2025

