# Temperature Predictions Feature Architecture

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                           User Interface                            │
│                         (Next.js Dashboard)                         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ HTTP GET Request
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                    Frontend API Client (api.ts)                     │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │  getLatestPredictions(): Promise<PredictionResponse>          │  │
│  │    - Fetches from /predictions/latest                         │  │
│  │    - Validates response structure                             │  │
│  │    - Handles errors gracefully                                │  │
│  └───────────────────────────────────────────────────────────────┘  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ HTTP Response (JSON)
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                   FastAPI Backend (api.py)                          │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │  @app.get("/predictions/latest")                              │  │
│  │    - Calls get_latest_prediction_from_s3()                    │  │
│  │    - Returns prediction data or error message                 │  │
│  └───────────────────────────────────────────────────────────────┘  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ boto3 S3 API
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                        S3 Data Layer (s3.py)                        │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │  get_latest_prediction_from_s3() -> dict | None               │  │
│  │    - Searches last 7 days in gold/ directory                  │  │
│  │    - Lists objects by date prefix                             │  │
│  │    - Sorts by LastModified                                    │  │
│  │    - Returns most recent prediction                           │  │
│  └───────────────────────────────────────────────────────────────┘  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ S3 GetObject
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                        AWS S3 (Gold Layer)                          │
│                                                                     │
│  s3://manoa-raspi-weather/gold/                                    │
│    ├── 2025-10-12/                                                 │
│    │   ├── 2025-10-12T02-00-00Z.json  ← 24h predictions           │
│    │   ├── 2025-10-12T14-00-00Z.json                              │
│    │   └── ...                                                     │
│    ├── 2025-10-13/                                                 │
│    │   └── ...                                                     │
│    └── 2025-10-18/                                                 │
│        └── (future predictions)                                    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## React Component Tree

```
Dashboard (page.tsx)
│
├── Header
│   └── Title: "The Manoa Manor Weather Station"
│
├── Daily Summary (DailySummary component)
│   ├── Today's Min/Max/Avg Temperature
│   ├── Humidity Average
│   └── Pressure Average
│
├── ★ Predictions Chart (PredictionsChart component) ★  [NEW]
│   ├── Card Header
│   │   ├── Icon (TrendingUp)
│   │   ├── Title: "24-Hour Temperature Forecast"
│   │   └── Description: "Prediction from {timestamp} • Model: {version}"
│   │
│   ├── Line Chart (Recharts)
│   │   ├── X-Axis: Time (MMM d HH:mm)
│   │   ├── Y-Axis: Temperature (°F)
│   │   ├── Grid
│   │   ├── Tooltip (interactive)
│   │   ├── Legend
│   │   └── Line: Predicted Temperature (24 points)
│   │
│   └── Summary Stats
│       ├── Current: {first_hour}°F
│       ├── 24h High: {max}°F (orange)
│       └── 24h Low: {min}°F (blue)
│
└── Grid Layout
    ├── Current Conditions (left sidebar)
    │   └── Latest reading with metrics
    │
    └── Historical Charts (main area)
        ├── Temperature Chart
        ├── Humidity Chart
        └── Pressure Chart
```

## Data Flow Sequence

```
1. User opens dashboard
   ↓
2. useEffect hook triggers on mount
   ↓
3. Call getLatestPredictions()
   ↓
4. Fetch /predictions/latest
   ↓
5. Backend calls get_latest_prediction_from_s3()
   ↓
6. Search S3 gold/ directory (last 7 days)
   ↓
7. Find most recent prediction file
   ↓
8. Download JSON from S3
   ↓
9. Parse and return prediction data
   ↓
10. Backend returns JSON response
   ↓
11. Frontend validates response
   ↓
12. Update React state: setPredictionsData()
   ↓
13. Re-render PredictionsChart component
   ↓
14. Transform data for recharts
   ↓
15. Render chart with 24 data points
   ↓
16. Display summary statistics
   ↓
17. Auto-refresh every 5 minutes (repeat from step 3)
```

## State Management

### Frontend State (page.tsx)
```typescript
const [predictionsData, setPredictionsData] = useState<PredictionResponse | null>(null);
const [isLoadingPredictions, setIsLoadingPredictions] = useState(true);
```

### Loading States
1. **Initial Load**: Shows skeleton animation
2. **Loading Complete**: Shows chart or empty state
3. **Error State**: Shows error message in empty state
4. **No Data State**: Shows "backfill in progress" message

## Error Handling Flow

```
Backend Error (S3 access, parsing, etc.)
   ↓
Return { error: "message", predictions: [] }
   ↓
Frontend receives error response
   ↓
Display empty state with error message
   ↓
No app crash, user sees helpful message
```

## File Structure

```
weather_app/
│
├── backend/
│   ├── src/weather/
│   │   ├── settings.py          [MODIFIED] +s3_gold_prefix
│   │   ├── s3.py                [MODIFIED] +get_latest_prediction_from_s3()
│   │   └── api.py               [MODIFIED] +/predictions/latest endpoint
│   └── test_predictions_endpoint.py  [NEW] Test script
│
├── frontend/
│   └── src/
│       ├── lib/
│       │   └── api.ts           [MODIFIED] +getLatestPredictions()
│       ├── components/weather/
│       │   └── predictions-chart.tsx  [NEW] Chart component
│       └── app/
│           └── page.tsx         [MODIFIED] +predictions integration
│
└── docs/
    ├── PREDICTIONS_CHART.md     [NEW] Feature documentation
    └── README.md                [MODIFIED] Updated features list
```

## Configuration Flow

```
Environment Variables (.env)
   ↓
settings.py (Pydantic Settings)
   ↓
s3.py (uses settings.s3_gold_prefix)
   ↓
S3 boto3 client
   ↓
AWS S3 API
```

## Chart Rendering Pipeline

```
Raw Prediction Data (from API)
   ↓
Transform for recharts:
   - Extract predictions array
   - Format timestamps (date-fns)
   - Round temperatures to 1 decimal
   ↓
ChartData Array:
   [{time, fullTime, temp_f, temp_c, hour_offset}, ...]
   ↓
Pass to Recharts <LineChart>
   ↓
Recharts renders:
   - SVG line path
   - X/Y axes
   - Grid
   - Dots at each point
   - Interactive tooltips
   ↓
Calculate summary stats:
   - Math.max() for high
   - Math.min() for low
   - First element for current
   ↓
Render summary stats below chart
```

## Integration Points

### 1. Backend → S3
- Uses existing boto3 client (`_s3` in s3.py)
- Uses existing S3 bucket and credentials
- Follows existing pattern for S3 functions

### 2. Backend → Frontend
- Uses existing FastAPI app
- Uses existing CORS configuration
- Follows existing endpoint patterns

### 3. Frontend → UI
- Uses existing shadcn/ui components (Card, etc.)
- Uses existing recharts library
- Uses existing styling system (Tailwind CSS)
- Follows existing component patterns

## Testing Strategy

### Unit Testing (Python)
```python
# backend/test_predictions_endpoint.py
- Test endpoint availability
- Test response structure
- Test error handling
```

### Integration Testing
```bash
# Manual testing flow
1. Start backend
2. Run test_predictions_endpoint.py
3. Start frontend
4. Verify chart displays
5. Check browser console (no errors)
6. Test with/without predictions
```

### TypeScript Compilation
```bash
cd frontend && npm run build
# Verifies type safety
```

## Performance Characteristics

### Backend
- **S3 Query Time**: ~100-500ms (depends on region)
- **Date Range**: Checks last 7 days
- **Objects per date**: Up to 10 checked
- **Pagination**: Handles large result sets

### Frontend
- **Initial Load**: ~1-2s (includes API call)
- **Chart Render**: <100ms (24 data points)
- **Re-renders**: Minimal (React optimization)
- **Auto-refresh**: Every 5 minutes

### Caching
- **Backend**: No caching (predictions change daily)
- **Frontend**: `cache: 'no-store'` (always fresh)
- **Browser**: Standard HTTP caching applies

## Future Extension Points

### 1. Backend
- Add endpoint for date range queries
- Add caching layer (Redis)
- Add prediction accuracy metrics
- Support multiple models

### 2. Frontend
- Add date picker for historical view
- Add prediction vs actual comparison
- Add confidence interval display
- Add export functionality

### 3. ML Integration
- Real-time prediction updates
- Model comparison view
- Uncertainty quantification
- Ensemble predictions

## Dependencies

### Backend (Python)
- boto3 (existing) - S3 client
- fastapi (existing) - Web framework
- pydantic (existing) - Settings validation

### Frontend (TypeScript)
- recharts (existing) - Charting
- date-fns (existing) - Date formatting
- shadcn/ui (existing) - UI components

**No new dependencies added!**

