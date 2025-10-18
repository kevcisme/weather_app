# Temperature Predictions Chart

## Overview

This document describes the implementation of the 24-hour temperature predictions chart that displays forecasts from the "gold" directory in S3.

## What Was Implemented

### Backend Changes

#### 1. Settings Configuration (`backend/src/weather/settings.py`)
- Added `s3_gold_prefix` setting with default value "gold"
- Allows configuration via `S3_GOLD_PREFIX` environment variable

#### 2. S3 Functions (`backend/src/weather/s3.py`)
Added two new functions for retrieving predictions:

**`get_latest_prediction_from_s3()`**
- Fetches the most recent prediction file from the gold layer
- Checks the last 7 days for predictions
- Returns the prediction with the most recent `prediction_timestamp`
- Returns `None` if no predictions are found

**`get_predictions_by_date_range(start_date, end_date)`**
- Retrieves all predictions within a specified date range
- Useful for historical prediction analysis (future enhancement)
- Returns sorted list of predictions

#### 3. FastAPI Endpoint (`backend/src/weather/api.py`)
Added new endpoint: `GET /predictions/latest`

**Response Format:**
```json
{
  "prediction_timestamp": "2025-10-12T02:00:00Z",
  "model_version": "lstm_v1_onnx",
  "prediction_horizon_hours": 24,
  "predictions": [
    {
      "hour_offset": 1,
      "predicted_timestamp": "2025-10-12T02:56:08.678364Z",
      "predicted_temp_f": 89.61,
      "predicted_temp_c": 32.01
    },
    // ... 23 more hourly predictions
  ],
  "backfilled": true
}
```

**Error Handling:**
- Gracefully handles missing predictions during backfill
- Returns informative error messages
- Never crashes - always returns valid JSON

### Frontend Changes

#### 1. API Client (`frontend/src/lib/api.ts`)
Added TypeScript interfaces and function:

**Interfaces:**
```typescript
interface PredictionPoint {
  hour_offset: number;
  predicted_timestamp: string;
  predicted_temp_f: number;
  predicted_temp_c: number;
}

interface PredictionResponse {
  prediction_timestamp: string | null;
  model_version?: string;
  prediction_horizon_hours?: number;
  predictions: PredictionPoint[];
  backfilled?: boolean;
  error?: string;
}
```

**Function:**
- `getLatestPredictions()`: Fetches latest predictions from backend
- Includes error handling and validation

#### 2. Predictions Chart Component (`frontend/src/components/weather/predictions-chart.tsx`)
New React component that displays the temperature forecast.

**Features:**
- Beautiful line chart showing 24-hour temperature predictions
- Loading state with animated skeleton
- Empty state with helpful message during backfill
- Chart displays:
  - Time on X-axis (formatted as "MMM d HH:mm")
  - Temperature in Fahrenheit on Y-axis
  - Smooth line with dots for each hour
  - Interactive tooltips with full timestamp and temperature
- Summary statistics below chart:
  - Current prediction (first hour)
  - 24-hour high (in orange)
  - 24-hour low (in blue)
- Metadata display:
  - Prediction timestamp
  - Model version
  - Backfill indicator

**Styling:**
- Matches existing UI theme using shadcn/ui components
- Uses recharts library (already installed)
- Responsive design works on mobile and desktop
- Color scheme consistent with other charts

#### 3. Main Dashboard (`frontend/src/app/page.tsx`)
Integrated predictions chart into the dashboard:

**Layout:**
1. Header
2. Daily Summary (full width)
3. **Predictions Chart (full width)** ← NEW
4. Grid layout:
   - Current Conditions (left sidebar)
   - Historical Charts (main area)

**Data Fetching:**
- Fetches predictions on component mount
- Auto-refreshes every 5 minutes (predictions don't change frequently)
- Independent loading states for each section
- Graceful error handling

## Usage

### Backend API

Start the backend server:
```bash
cd backend
uvicorn weather.api:app --reload
```

Test the endpoint:
```bash
curl http://localhost:8000/predictions/latest
```

### Frontend

Start the development server:
```bash
cd frontend
npm run dev
```

Visit http://localhost:3000 to see the dashboard with predictions.

## Data Flow

```
S3 gold/ directory
    ↓
get_latest_prediction_from_s3()
    ↓
FastAPI /predictions/latest endpoint
    ↓
Frontend getLatestPredictions()
    ↓
PredictionsChart component
    ↓
Rendered chart on dashboard
```

## Handling Backfill Period

Since predictions are currently being backfilled, the implementation gracefully handles missing data:

1. **Backend**: Returns empty predictions array with error message
2. **Frontend**: Displays helpful empty state with message:
   - "No predictions available yet. Predictions are being backfilled."
   - "Temperature predictions will appear here once the backfill is complete."

Once predictions are available for today's date (October 18), the chart will automatically display them.

## Future Enhancements

Potential improvements that could be added:

1. **Historical Predictions View**: Use `get_predictions_by_date_range()` to show past predictions vs actuals
2. **Prediction Accuracy Metrics**: Compare predictions to actual readings
3. **Multiple Time Horizons**: Show different prediction horizons (12h, 24h, 48h)
4. **Confidence Intervals**: Display uncertainty bounds if model provides them
5. **Download Options**: Export predictions as CSV or JSON
6. **Comparison Mode**: Overlay predictions on historical charts

## Configuration

### Environment Variables

**Backend** (`.env` in `backend/src/weather/`):
```bash
# S3 Configuration
S3_BUCKET=manoa-raspi-weather
S3_PREFIX=samples
S3_SILVER_PREFIX=silver
S3_GOLD_PREFIX=gold  # Default: "gold"
```

**Frontend** (`.env.local` in `frontend/`):
```bash
# Only needed for Mac local development
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Testing

### Manual Testing Checklist

- [ ] Backend endpoint returns data (or graceful error)
- [ ] Frontend fetches and displays predictions
- [ ] Chart renders correctly
- [ ] Loading states work
- [ ] Empty state shows during backfill
- [ ] Chart updates when predictions become available
- [ ] Tooltips show correct data
- [ ] Summary stats calculate correctly
- [ ] Auto-refresh works (wait 5 minutes)
- [ ] Mobile responsive layout

### Test with Mock Data

You can test locally by placing a prediction file in S3:
```bash
# Upload a sample prediction
aws s3 cp /path/to/prediction.json s3://manoa-raspi-weather/gold/2025-10-18/2025-10-18T00-00-00Z.json
```

## Troubleshooting

### Predictions not showing up

1. Check S3 gold directory has files:
   ```bash
   aws s3 ls s3://manoa-raspi-weather/gold/ --recursive
   ```

2. Check backend logs for errors:
   ```bash
   # Look for "Fetching latest prediction from gold layer"
   # and "Found latest prediction: ..." or "No predictions found"
   ```

3. Test the API directly:
   ```bash
   curl http://localhost:8000/predictions/latest | jq
   ```

4. Check frontend console for errors:
   - Open browser DevTools → Console
   - Look for "Error fetching predictions"

### Chart not rendering

1. Verify data structure matches TypeScript interfaces
2. Check browser console for React errors
3. Ensure recharts is installed: `npm list recharts`
4. Try hard refresh (Cmd+Shift+R on Mac)

## Related Files

- Backend:
  - `backend/src/weather/settings.py` - Configuration
  - `backend/src/weather/s3.py` - S3 data access
  - `backend/src/weather/api.py` - API endpoints
  
- Frontend:
  - `frontend/src/lib/api.ts` - API client
  - `frontend/src/components/weather/predictions-chart.tsx` - Chart component
  - `frontend/src/app/page.tsx` - Main dashboard

- Models:
  - `models/daily_predictions.py` - Generates predictions
  - `models/backfill_predictions.py` - Backfills historical predictions
  - `models/BACKFILL_GUIDE.md` - Backfill documentation

