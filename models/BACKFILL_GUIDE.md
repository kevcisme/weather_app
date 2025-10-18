# Backfilling Predictions Guide

This guide explains how to backfill historical predictions to populate the gold layer.

## Quick Start

### 1. Install Dependencies

First, you need to install the required Python packages:

```bash
cd models
pip install -r requirements-predictions.txt
```

Or if using conda:
```bash
conda create -n weather-predictions python=3.11
conda activate weather-predictions
pip install -r requirements-predictions.txt
```

### 2. Set Environment Variables

Make sure AWS credentials are set:

```bash
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export S3_BUCKET=manoa-raspi-weather
```

Or they can be loaded from a `.env` file.

### 3. Run the Backfill

**Backfill last 7 days:**
```bash
python3 backfill_predictions.py --days 7
```

**Dry run (see what would happen):**
```bash
python3 backfill_predictions.py --days 7 --dry-run
```

**Specific date range:**
```bash
python3 backfill_predictions.py --date-range 2025-10-11 2025-10-18
```

**Force overwrite existing predictions:**
```bash
python3 backfill_predictions.py --days 7 --force
```

## How It Works

The backfill script simulates what predictions would have been made at 2:00 AM on each day:

```
For each date in the range:
  1. Set prediction timestamp to 2:00 AM on that date
  2. Fetch historical data from 48 hours before that time
  3. Take the last 24 hours of temperatures
  4. Run ONNX inference to generate 24-hour predictions
  5. Save to S3 gold layer with "backfilled": true flag
```

### Example

If backfilling October 15, 2025:
- **Prediction timestamp**: 2025-10-15 02:00:00 UTC
- **Historical data window**: 2025-10-13 02:00:00 to 2025-10-15 02:00:00
- **Input to model**: Last 24 temperatures before 2:00 AM on Oct 15
- **Output**: 24 predictions for Oct 15 03:00 through Oct 16 02:00
- **S3 location**: `gold/2025-10-15/2025-10-15T02-00-00Z.json`

## Command Options

```
python3 backfill_predictions.py --help

Options:
  --days N              Backfill last N days (from today backwards)
  --date-range START END  Backfill specific date range (YYYY-MM-DD)
  --skip-existing       Skip dates that already have predictions (default)
  --force               Overwrite existing predictions
  --dry-run             Show what would be done without uploading
```

## Output Format

Each backfilled prediction file includes a `"backfilled": true` flag:

```json
{
  "prediction_timestamp": "2025-10-15T02:00:00Z",
  "model_version": "lstm_v1_onnx",
  "prediction_horizon_hours": 24,
  "backfilled": true,
  "predictions": [...]
}
```

This distinguishes backfilled predictions from real-time predictions.

## Verification

After running the backfill, verify the predictions were created:

```bash
# List all predictions
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive

# Count predictions
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive | wc -l

# Download a specific prediction
aws s3 cp s3://manoa-raspi-weather/gold/2025-10-15/2025-10-15T02-00-00Z.json - | jq '.'
```

## Troubleshooting

### "No data found"

If the script can't find data for a date:
- Check that silver layer has data for that date
- Verify the date range is correct
- Ensure AWS credentials have S3 read access

```bash
# Check if data exists
aws s3 ls s3://manoa-raspi-weather/silver/2025-10-15/
```

### "Insufficient data"

The model needs at least 24 hourly readings. If readings are sparse:
- Increase the lookback window (script uses 48 hours by default)
- Check data collection was running during that period

### "ModuleNotFoundError"

Install the required dependencies:
```bash
cd models
pip install -r requirements-predictions.txt
```

## Performance

- **Processing time**: ~2-3 seconds per date
- **7 days backfill**: ~15-20 seconds total
- **30 days backfill**: ~60-90 seconds total

The script processes dates sequentially and includes all logging for transparency.

## Best Practices

1. **Always dry-run first**: Use `--dry-run` to verify the date range and check for data availability

2. **Monitor progress**: The script logs each step so you can track progress

3. **Skip existing by default**: The script won't overwrite existing predictions unless you use `--force`

4. **Verify results**: After backfilling, spot-check a few predictions to ensure they look reasonable

## Example Session

```bash
# Activate environment (if using conda/venv)
conda activate weather-predictions

# Set AWS credentials
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret

# Dry run to see what would happen
python3 backfill_predictions.py --days 7 --dry-run

# Looks good, run for real
python3 backfill_predictions.py --days 7

# Verify results
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive | tail -10
```

## Scheduling

You can schedule regular backfills to catch up on any missing predictions:

**Weekly backfill (cron):**
```cron
# Run every Monday at 3:00 AM to catch up on any missed predictions
0 3 * * 1 /path/to/models/backfill_predictions.py --days 7
```

This ensures any gaps in the gold layer are filled.

## Limitations

1. **Data availability**: Can only backfill for dates where historical silver layer data exists
2. **Model versioning**: Uses current model; doesn't replay with historical model versions
3. **Recursive accuracy**: Predictions 12-24 hours out may be less accurate due to error accumulation

## Future Enhancements

- [ ] Parallel processing for faster backfills
- [ ] Progress bar for long date ranges
- [ ] Automatic gap detection and filling
- [ ] Validation against actual temperatures
- [ ] Model versioning support

---

For more information, see:
- `PREDICTIONS_README.md` - Complete ML system documentation
- `daily_predictions.py` - Real-time prediction script
- `README.md` - Overall project documentation

