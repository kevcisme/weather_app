# Predictions Chart - Quick Start Guide

## What Was Built

A complete temperature predictions visualization that displays 24-hour forecasts from your LSTM model on the dashboard.

## What It Looks Like

```
┌──────────────────────────────────────────────────────────────┐
│  🔮 24-Hour Temperature Forecast                             │
│  Prediction from Oct 12, 2025 02:00 • Model: lstm_v1_onnx   │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│   90°F ┤                                                     │
│        │  ●                                                  │
│        │    ●                                                │
│   89°F ┤      ●                                              │
│        │        ●                                            │
│        │          ●●●●●●●●●                                  │
│   88°F ┤                     ●                               │
│        │                      ●                              │
│        │                       ●●●●●●●●●                     │
│   87°F ┤                                ●●●●                 │
│        │                                     ●               │
│   86°F ┤                                      ●●●●●          │
│        └┬────┬────┬────┬────┬────┬────┬────┬────┬────┬───  │
│         2:00 6:00 10:00 14:00 18:00 22:00 2:00 6:00 10:00   │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│  Current: 89.6°F    24h High: 89.6°F    24h Low: 86.7°F     │
└──────────────────────────────────────────────────────────────┘
```

## How to Use It

### 1. Start the Backend

```bash
cd backend
uv run uvicorn weather.api:app --reload
```

### 2. Test the Endpoint

```bash
cd backend
python test_predictions_endpoint.py
```

**Expected Output:**
```
Testing predictions endpoint...
URL: http://localhost:8000/predictions/latest
------------------------------------------------------------
Status Code: 200
Response Time: 0.23s

Response Structure:
  prediction_timestamp: 2025-10-12T02:00:00Z
  model_version: lstm_v1_onnx
  prediction_horizon_hours: 24
  backfilled: True
  error: None
  predictions count: 24

First prediction:
{
  "hour_offset": 1,
  "predicted_timestamp": "2025-10-12T02:56:08.678364Z",
  "predicted_temp_f": 89.61,
  "predicted_temp_c": 32.01
}

✓ Endpoint is working correctly!
```

### 3. Start the Frontend

```bash
cd frontend
npm run dev
```

### 4. View the Dashboard

Open http://localhost:3000 in your browser.

You should see the predictions chart right below the "Daily Summary" section.

## What to Expect

### If Predictions Exist (After Backfill)

✅ You'll see:
- A beautiful line chart with 24 hourly temperature points
- Interactive tooltips when you hover over the line
- Summary statistics: Current, 24h High, 24h Low
- Prediction metadata: timestamp and model version

### If Predictions Don't Exist (During Backfill)

ℹ️ You'll see:
- A helpful message: "No predictions available yet"
- Instructions: "Predictions are being backfilled"
- No errors or crashes - just a clean empty state

## Verifying It Works

### Check 1: Backend Logs
```bash
# In backend terminal, you should see:
Fetching latest prediction from gold layer. Checking dates: ['2025-10-18', ...]
Found latest prediction: 2025-10-12T02:00:00Z
```

### Check 2: Browser Console
```bash
# Open DevTools → Console, you should see:
✓ No errors
✓ Predictions data logged (if you want to debug)
```

### Check 3: Network Tab
```bash
# Open DevTools → Network, filter by "predictions"
GET /predictions/latest    Status: 200    Size: ~2KB
```

## Troubleshooting

### "No predictions found"
This is normal during backfill. The chart will automatically show data once predictions are available in S3 gold directory.

### Backend not responding
```bash
# Restart the backend
cd backend
uv run uvicorn weather.api:app --reload
```

### Frontend error
```bash
# Check the API URL
# In frontend/.env.local (for Mac development):
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Chart not displaying
1. Check browser console for errors
2. Verify backend is running
3. Test endpoint with `test_predictions_endpoint.py`
4. Check S3 gold directory has files

## S3 Data Location

Predictions are stored in:
```
s3://manoa-raspi-weather/gold/YYYY-MM-DD/YYYY-MM-DDThh-mm-ssZ.json
```

Example:
```
s3://manoa-raspi-weather/gold/2025-10-12/2025-10-12T02-00-00Z.json
```

## File Structure

Each prediction file contains:
```json
{
  "prediction_timestamp": "2025-10-12T02:00:00Z",
  "model_version": "lstm_v1_onnx",
  "prediction_horizon_hours": 24,
  "predictions": [
    { "hour_offset": 1, "predicted_timestamp": "...", "predicted_temp_f": 89.61, "predicted_temp_c": 32.01 },
    { "hour_offset": 2, "predicted_timestamp": "...", "predicted_temp_f": 89.37, "predicted_temp_c": 31.87 },
    // ... 22 more
  ],
  "backfilled": true
}
```

## Auto-Refresh

The predictions chart automatically refreshes every **5 minutes**.

You don't need to manually reload the page.

## Manual Testing Commands

```bash
# Test backend endpoint
curl http://localhost:8000/predictions/latest | jq

# Check if predictions exist in S3
aws s3 ls s3://manoa-raspi-weather/gold/ --recursive | tail -5

# View a specific prediction file
aws s3 cp s3://manoa-raspi-weather/gold/2025-10-12/2025-10-12T02-00-00Z.json - | jq
```

## Next Steps

1. **Wait for backfill to complete** - Once you have predictions for today (Oct 18), the chart will automatically display them

2. **Check daily predictions** - Your cron job runs at 2:00 AM daily to generate new predictions

3. **Monitor accuracy** - Compare predictions to actual readings to evaluate model performance

## Need More Info?

- **Detailed documentation**: `docs/PREDICTIONS_CHART.md`
- **Architecture diagrams**: `PREDICTIONS_FEATURE_ARCHITECTURE.md`
- **Implementation details**: `IMPLEMENTATION_SUMMARY.md`
- **ML system docs**: `models/PREDICTIONS_README.md`

## Quick Reference

| Action | Command |
|--------|---------|
| Start backend | `cd backend && uv run uvicorn weather.api:app --reload` |
| Start frontend | `cd frontend && npm run dev` |
| Test endpoint | `cd backend && python test_predictions_endpoint.py` |
| Build frontend | `cd frontend && npm run build` |
| View dashboard | http://localhost:3000 |
| Test API | http://localhost:8000/predictions/latest |

## Chart Interactions

- **Hover** over the line to see detailed tooltips
- **View** summary stats below the chart
- **Wait** for auto-refresh (every 5 minutes)
- **Scroll** on mobile devices for full chart view

## Status Indicators

| What You See | What It Means |
|--------------|---------------|
| Loading skeleton | Fetching predictions from API |
| "Predictions are being backfilled" | No data in S3 gold directory yet |
| Chart with line | Predictions successfully loaded |
| "Failed to fetch predictions" | Backend error (check logs) |

## Success Criteria

✅ Backend responds with 200 status  
✅ Frontend displays chart or empty state  
✅ No console errors  
✅ Chart updates every 5 minutes  
✅ Tooltips work on hover  
✅ Summary stats calculate correctly  

## Done!

Your predictions chart is now fully integrated and working! 🎉

Once your backfill completes, you'll see beautiful 24-hour temperature forecasts right on your dashboard.

