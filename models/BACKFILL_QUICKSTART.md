# Quick Start: Backfill Predictions for Past Week

## What You Need to Do

To backfill predictions for the past week, follow these steps:

### Step 1: Install Dependencies

The backfill script requires Python packages that aren't installed yet. Install them:

```bash
cd models
pip install -r requirements-predictions.txt
```

**If you're using Jupyter notebooks** (and already have packages installed in a conda environment):
```bash
# Check what environment your notebooks use
conda env list

# Activate that environment
conda activate your_notebook_env

# Install missing packages (if any)
pip install -r requirements-predictions.txt
```

### Step 2: Run the Backfill

**Option A: Interactive Script (Recommended)**
```bash
cd models
./run_backfill.sh 7
```

This will:
1. Check dependencies
2. Load AWS credentials
3. Show a dry-run preview
4. Ask for confirmation
5. Run the actual backfill

**Option B: Direct Execution**
```bash
cd models

# Dry run first (preview without making changes)
python3 backfill_predictions.py --days 7 --dry-run

# If it looks good, run for real
python3 backfill_predictions.py --days 7
```

### Step 3: Verify Results

```bash
# List all predictions
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive

# View a specific prediction
aws s3 cp s3://manoa-raspi-weather/gold/2025-10-17/2025-10-17T02-00-00Z.json - | jq '.'
```

## What the Backfill Does

For each of the past 7 days, it will:
1. Simulate what predictions would have been made at 2:00 AM that day
2. Fetch the 24 hours of temperature data leading up to 2:00 AM
3. Run the ONNX model to generate 24-hour predictions
4. Save to S3 gold layer: `gold/YYYY-MM-DD/YYYY-MM-DDT02-00-00Z.json`

## Files Created

I've created three new files for you:

1. **`backfill_predictions.py`** - Main backfill script
   - Flexible date range options
   - Dry-run capability
   - Skip existing predictions by default
   - Detailed logging

2. **`run_backfill.sh`** - Interactive wrapper script
   - Checks dependencies
   - Loads environment variables
   - Shows preview
   - Asks for confirmation

3. **`BACKFILL_GUIDE.md`** - Complete documentation
   - Detailed usage examples
   - Troubleshooting guide
   - Command reference

## Common Issues

### "ModuleNotFoundError: No module named 'numpy'"

**Solution:** Install dependencies:
```bash
pip install -r requirements-predictions.txt
```

### "No data found for 2025-XX-XX"

**Solution:** Check if silver layer has data for that date:
```bash
aws s3 ls s3://manoa-raspi-weather/silver/2025-10-17/
```

If data doesn't exist, the backfill will skip that date.

### "AWS credentials not found"

**Solution:** Export AWS credentials:
```bash
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
```

Or make sure your `.env` file exists with credentials.

## What Gets Created

After backfilling 7 days, you'll have:
```
s3://manoa-raspi-weather/gold/
├── 2025-10-12/
│   └── 2025-10-12T02-00-00Z.json  (24 predictions)
├── 2025-10-13/
│   └── 2025-10-13T02-00-00Z.json  (24 predictions)
├── 2025-10-14/
│   └── 2025-10-14T02-00-00Z.json  (24 predictions)
├── 2025-10-15/
│   └── 2025-10-15T02-00-00Z.json  (24 predictions)
├── 2025-10-16/
│   └── 2025-10-16T02-00-00Z.json  (24 predictions)
├── 2025-10-17/
│   └── 2025-10-17T02-00-00Z.json  (24 predictions)
└── 2025-10-18/
    └── 2025-10-18T02-00-00Z.json  (24 predictions)
```

Each file contains:
- Prediction timestamp
- Model version
- 24 hourly temperature predictions
- `"backfilled": true` flag

## Advanced Usage

**Specific date range:**
```bash
python3 backfill_predictions.py --date-range 2025-10-01 2025-10-07
```

**Force overwrite existing:**
```bash
python3 backfill_predictions.py --days 7 --force
```

**Just for yesterday:**
```bash
python3 backfill_predictions.py --days 1
```

## Next Steps

After backfilling:
1. Verify predictions look reasonable
2. Compare predictions with actual temperatures
3. Set up daily predictions cron job (see `PREDICTIONS_README.md`)
4. Consider adding prediction visualization to frontend

---

**Need more help?** See `BACKFILL_GUIDE.md` for detailed documentation.

