# Weather Station Application

A full-stack weather monitoring application with real-time data collection, S3 storage, and beautiful visualization dashboard.

## Architecture

```
┌─────────────────┐       ┌──────────────────┐       ┌─────────────┐
│   Raspberry Pi  │       │   FastAPI        │       │   Next.js   │
│   (Sense HAT)   │──────▶│   Backend        │◀──────│   Frontend  │
│                 │       │                  │       │  Dashboard  │
└─────────────────┘       └────────┬─────────┘       └─────────────┘
                                   │
                                   │ Uploads readings
                                   │ Fetches history
                                   ▼
                          ┌─────────────────────────┐
                          │   AWS S3                │
                          │   Medallion Architecture│
                          │   Bronze│Silver│Gold    │
                          └─────────┬───────────────┘
                                    │
                                    │ Predictions
                                    ▼
                          ┌─────────────────────────┐
                          │   LSTM ML Model (ONNX)  │
                          │   Daily at 2:00 AM      │
                          │   24h Forecasts         │
                          └─────────────────────────┘
```

### Medallion Architecture

The application uses a **medallion architecture** pattern with three data layers:

- **Bronze Layer** (`samples/`): Raw sensor readings, source of truth
- **Silver Layer** (`silver/`): Enriched data with calculated metrics
  - Dew point (temperature + humidity)
  - Pressure trends (3h/6h changes)
  - Daily statistics (min/max/avg)
  - Comfort index
- **Gold Layer** (`gold/`): ML predictions and analytics
  - LSTM-based temperature forecasts
  - 24-hour prediction horizon
  - Model versioning and metadata

This architecture provides:
- **Data quality**: Raw data always preserved
- **Flexibility**: Easy to add new metrics via backfill
- **Performance**: Pre-calculated metrics for fast queries
- **Recovery**: Can regenerate silver/gold layers from bronze anytime
- **ML Integration**: Predictions stored alongside observations

## Features

### Backend (FastAPI + Python)
- 🌡️ Real-time sensor data collection from Raspberry Pi Sense HAT
- ☁️ Automatic upload to AWS S3 with organized date-based structure
- 📊 RESTful API endpoints for current and historical data
- ⚙️ Configurable sampling intervals
- 🔒 Environment-based configuration
- 🏗️ Medallion architecture (bronze/silver/gold layers)
- 🔄 Backfill utility for regenerating metrics
- 📈 Advanced metrics: dew point, pressure trends, daily stats
- 🤖 LSTM-based temperature predictions (gold layer)

### Frontend (Next.js + TypeScript)
- 📱 Responsive, modern dashboard interface
- 📈 Interactive charts for temperature, humidity, and pressure
- ⏱️ Real-time updates (auto-refresh every 60 seconds)
- 📅 Flexible time range selection (1 hour to 7 days)
- 🎨 Beautiful UI built with Shadcn UI and Tailwind CSS
- 🌡️ Dew point display with comfort indicators
- 📊 Pressure trend visualization with weather forecasting
- 📋 Daily summary statistics
- 🔮 24-hour temperature forecast chart with ML predictions

### Machine Learning (LSTM + ONNX)
- 🧠 2-layer LSTM neural network for temperature forecasting
- 📉 Sub-degree prediction accuracy (RMSE: 1.04°F, R²: 0.80)
- ⚡ ONNX deployment for efficient inference (~12× faster than PyTorch)
- 🔄 Recursive autoregressive 24-hour predictions
- 📅 Automated daily predictions at 2:00 AM
- 📊 Predictions stored in gold layer with versioning
- 🎯 Trained on historical weather patterns

## Quick Start

### Prerequisites
- Python 3.11+ with uv package manager
- Node.js 18+ and npm
- AWS account with S3 bucket
- Raspberry Pi with Sense HAT (or use emulator for testing)

### 1. Backend Setup

```bash
cd backend

# Create .env file from environment variables
cat > src/weather/.env << EOF
AWS_ACCESS_KEY_ID=your_access_key_here
AWS_SECRET_ACCESS_KEY=your_secret_key_here
AWS_REGION=us-west-2
S3_BUCKET=your-bucket-name
S3_PREFIX=samples
SAMPLE_INTERVAL_SEC=900
EOF

# Install dependencies
uv sync

# Run the API server
uv run uvicorn weather.api:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

**API Endpoints:**
- `GET /latest` - Current weather reading with daily stats
- `GET /history?hours=24` - Historical readings (1-168 hours)
- `GET /predictions/latest` - Latest 24-hour temperature forecast

### 2. Frontend Setup

```bash
cd frontend

# Create environment file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Install dependencies
npm install

# Run the development server
npm run dev
```

The dashboard will be available at `http://localhost:3000`

## Project Structure

```
weather_app/
├── backend/
│   ├── src/weather/
│   │   ├── api.py              # FastAPI application
│   │   ├── collector.py        # Data collection logic
│   │   ├── s3.py              # S3 integration
│   │   ├── settings.py        # Configuration
│   │   ├── calculations.py    # Metrics calculations
│   │   └── hat.py             # Sense HAT interface
│   ├── mock_data/             # Sample data for testing
│   ├── backfill_silver.py     # Silver layer backfill utility
│   └── pyproject.toml
│
├── frontend/
│   ├── src/
│   │   ├── app/               # Next.js pages
│   │   ├── components/        # React components
│   │   └── lib/               # Utilities and API client
│   └── package.json
│
├── models/                    # Machine Learning
│   ├── daily_predictions.py   # Automated prediction script
│   ├── run_predictions.sh     # Cron wrapper script
│   ├── weather_data_reader.py # S3 data reader utility
│   ├── lstm_pytorch.ipynb     # Model training notebook
│   ├── export_lstm_to_onnx.ipynb # ONNX conversion
│   ├── lstm-eda.ipynb         # Exploratory data analysis
│   ├── lstm_temperature_model.onnx # Deployed model
│   ├── temperature_scaler.pkl # Data normalization
│   ├── deployment_config.json # Model configuration
│   ├── PREDICTIONS_README.md  # ML system documentation
│   └── requirements-predictions.txt # ML dependencies
│
├── scripts/                   # Deployment & maintenance
│   ├── deploy/               # Deployment automation
│   ├── dev/                  # Development utilities
│   └── maintenance/          # System management
│
└── docs/                      # Documentation
```

## Data Format

### Bronze Layer (Raw Sensor Data)
Weather readings are stored as JSON in S3:

```json
{
  "ts": "2025-10-07T12:31:00.000Z",
  "temp_c": 22.5,
  "temp_f": 72.5,
  "humidity": 45.2,
  "pressure": 1013.25,
  "temp_from_humidity": 23.1,
  "temp_from_pressure": 22.8,
  "cpu_temp": 45.0
}
```

### Silver Layer (Enriched Data)
Includes all bronze fields plus calculated metrics:

```json
{
  "ts": "2025-10-07T12:31:00.000Z",
  "temp_f": 72.5,
  "humidity": 45.2,
  "pressure": 1013.25,
  "dew_point_f": 50.2,
  "dew_point_c": 10.1,
  "comfort_index": "comfortable",
  "pressure_trend_3h": -2.5,
  "pressure_trend_6h": -4.2,
  "pressure_trend_label": "falling",
  "daily_temp_min": 68.0,
  "daily_temp_max": 75.0,
  "daily_temp_avg": 71.5
}
```

### Gold Layer (ML Predictions)
Predictions include timestamps, model metadata, and forecasts:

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
    ...
  ]
}
```

**S3 Structure:**
```
s3://your-bucket/
  ├── samples/ (Bronze - Raw Data)
  │   ├── 2025-10-07/
  │   │   ├── 2025-10-07T00-31-00Z.json
  │   │   ├── 2025-10-07T01-31-00Z.json
  │   │   └── ...
  │   └── 2025-10-08/
  │       └── ...
  ├── silver/ (Silver - Enriched Data)
  │   ├── 2025-10-07/
  │   │   ├── 2025-10-07T00-31-00Z.json
  │   │   └── ...
  │   └── 2025-10-08/
  │       └── ...
  └── gold/ (Gold - ML Predictions)
      ├── 2025-10-07/
      │   └── 2025-10-07T02-00-00Z.json
      └── 2025-10-08/
          └── 2025-10-08T02-00-00Z.json
```

## Machine Learning Predictions

The system includes an LSTM-based temperature forecasting model that generates daily predictions. The model is trained on historical weather data and deployed using ONNX for efficient inference.

### Architecture

```
┌──────────────────────────────────────────────────────────┐
│  Daily Cron Job (2:00 AM)                                │
│  models/run_predictions.sh                               │
└────────────────────────┬─────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────┐
│  daily_predictions.py                                    │
│  ┌────────────────────────────────────────────────────┐  │
│  │ 1. Load ONNX Model & Scaler                        │  │
│  │    - lstm_temperature_model.onnx                   │  │
│  │    - temperature_scaler.pkl                        │  │
│  └────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────┐  │
│  │ 2. Fetch Historical Data (24h from Silver Layer)  │  │
│  │    - WeatherDataReader                             │  │
│  │    - Filters: 40°F < temp < 120°F                 │  │
│  └────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────┐  │
│  │ 3. Run ONNX Inference                              │  │
│  │    - Input: Last 24 hourly temperatures           │  │
│  │    - Output: Next 24 hourly predictions           │  │
│  │    - Method: Recursive autoregressive             │  │
│  └────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────┐  │
│  │ 4. Save to S3 Gold Layer                          │  │
│  │    - Format: gold/YYYY-MM-DD/timestamp.json       │  │
│  │    - Includes: predictions + metadata             │  │
│  └────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
```

### Mathematical Formulation

#### LSTM Model

The temperature forecasting system uses a **2-layer LSTM** (Long Short-Term Memory) network, which is a type of recurrent neural network designed to capture long-term temporal dependencies in sequential data.

**Model Architecture:**
- **Input layer**: Univariate time series (temperature only)
- **LSTM layers**: 2 stacked layers with hidden dimensions \([64, 32]\)
- **Output layer**: Fully connected layer mapping to single temperature prediction
- **Dropout**: 0.2 between LSTM layers for regularization

#### LSTM Cell Equations

For each LSTM layer \(l\) at time step \(t\), the cell computes:

**Input Gate:**
\[
i_t^{(l)} = \sigma(W_i^{(l)} x_t^{(l)} + U_i^{(l)} h_{t-1}^{(l)} + b_i^{(l)})
\]

**Forget Gate:**
\[
f_t^{(l)} = \sigma(W_f^{(l)} x_t^{(l)} + U_f^{(l)} h_{t-1}^{(l)} + b_f^{(l)})
\]

**Cell Gate (Candidate Values):**
\[
\tilde{C}_t^{(l)} = \tanh(W_c^{(l)} x_t^{(l)} + U_c^{(l)} h_{t-1}^{(l)} + b_c^{(l)})
\]

**Cell State Update:**
\[
C_t^{(l)} = f_t^{(l)} \odot C_{t-1}^{(l)} + i_t^{(l)} \odot \tilde{C}_t^{(l)}
\]

**Output Gate:**
\[
o_t^{(l)} = \sigma(W_o^{(l)} x_t^{(l)} + U_o^{(l)} h_{t-1}^{(l)} + b_o^{(l)})
\]

**Hidden State:**
\[
h_t^{(l)} = o_t^{(l)} \odot \tanh(C_t^{(l)})
\]

Where:
- \(\sigma\) is the sigmoid activation function: \(\sigma(x) = \frac{1}{1 + e^{-x}}\)
- \(\tanh\) is the hyperbolic tangent activation: \(\tanh(x) = \frac{e^x - e^{-x}}{e^x + e^{-x}}\)
- \(\odot\) represents element-wise multiplication (Hadamard product)
- \(W, U, b\) are learnable weight matrices and bias vectors
- \(x_t^{(l)}\) is the input at time \(t\) to layer \(l\)
- \(h_t^{(l)}\), \(C_t^{(l)}\) are the hidden state and cell state

#### Full Model Forward Pass

Given an input sequence of temperatures \(\mathbf{X} = [x_1, x_2, ..., x_T]\) where \(T = 24\) (24 hours):

1. **Normalization**: Apply StandardScaler transformation
   \[
   x'_t = \frac{x_t - \mu}{\sigma}
   \]
   where \(\mu\) and \(\sigma\) are learned from training data

2. **Layer 1 (LSTM 64 units)**: Process sequence through first LSTM layer
   \[
   h_t^{(1)} = \text{LSTM}_1(x'_t, h_{t-1}^{(1)}, C_{t-1}^{(1)})
   \]

3. **Dropout**: Apply dropout with probability \(p = 0.2\)
   \[
   \tilde{h}_t^{(1)} = \text{Dropout}(h_t^{(1)}, p=0.2)
   \]

4. **Layer 2 (LSTM 32 units)**: Process through second LSTM layer
   \[
   h_t^{(2)} = \text{LSTM}_2(\tilde{h}_t^{(1)}, h_{t-1}^{(2)}, C_{t-1}^{(2)})
   \]

5. **Sequence Output**: Take final hidden state
   \[
   h_T^{(2)} \in \mathbb{R}^{32}
   \]

6. **Final Dropout**: Apply dropout before output layer
   \[
   \tilde{h}_T^{(2)} = \text{Dropout}(h_T^{(2)}, p=0.2)
   \]

7. **Output Layer**: Linear transformation to prediction
   \[
   y' = W_{out} \tilde{h}_T^{(2)} + b_{out}, \quad W_{out} \in \mathbb{R}^{1 \times 32}
   \]

8. **Denormalization**: Inverse scale to get temperature
   \[
   y = y' \cdot \sigma + \mu
   \]

#### Recursive Multi-Step Prediction

For 24-hour forecasts, the model uses **autoregressive prediction**:

\[
\hat{y}_{t+1} = f_\theta(\mathbf{X}_t)
\]
\[
\hat{y}_{t+2} = f_\theta([\mathbf{X}_t[1:], \hat{y}_{t+1}])
\]
\[
\vdots
\]
\[
\hat{y}_{t+24} = f_\theta([\mathbf{X}_{t+23}[1:], \hat{y}_{t+23}])
\]

Where \(f_\theta\) represents the full LSTM model with parameters \(\theta\), and each prediction feeds back as input for the next timestep.

#### Loss Function

The model was trained using **Mean Squared Error (MSE)** loss:

\[
\mathcal{L}(\theta) = \frac{1}{N} \sum_{i=1}^{N} (y_i - \hat{y}_i)^2
\]

with **Adam optimizer** and learning rate scheduling.

### Training Details

The model was trained on historical weather data with the following specifications:

**Hyperparameters:**
- **Sequence Length**: 24 hours (look-back window)
- **Forecast Horizon**: 1 hour (then recursively applied)
- **Hidden Dimensions**: [64, 32]
- **Dropout Rate**: 0.2
- **Batch Size**: 32
- **Learning Rate**: 0.001 (Adam optimizer)
- **Epochs**: 100 (with early stopping)

**Data Preprocessing:**
- **Normalization**: StandardScaler on temperature values
- **Filtering**: Removed outliers (temp < 40°F or temp > 120°F)
- **Train/Test Split**: 80/20 temporal split (no shuffling)

**Performance Metrics** (on test set):
- **RMSE**: 1.04°F (0.58°C)
- **MAE**: 0.59°F (0.33°C)
- **R² Score**: 0.80

These metrics indicate the model explains 80% of the variance in temperature and has sub-degree prediction accuracy for single-step forecasts.

### Model Deployment

The trained PyTorch model is converted to **ONNX format** for production deployment:

**Benefits of ONNX:**
- **Performance**: ~12× faster inference than PyTorch (0.073ms vs 0.922ms per prediction)
- **Portability**: Hardware-agnostic, no PyTorch runtime dependency
- **Size**: Compact model file (120 KB)
- **Optimization**: Built-in graph optimizations

**Files Required:**
- `lstm_temperature_model.onnx` - ONNX model file
- `temperature_scaler.pkl` - StandardScaler for normalization
- `deployment_config.json` - Model metadata and configuration

### Usage

#### Running Predictions Manually

```bash
cd models

# Install dependencies
pip install -r requirements-predictions.txt

# Run prediction script
python3 daily_predictions.py
```

Output example:
```
============================================================
Starting Daily Weather Prediction Job
============================================================
2025-10-18 02:00:00 - INFO - ✓ ONNX predictor initialized
2025-10-18 02:00:00 - INFO - Fetching 48h of historical data from S3...
2025-10-18 02:00:01 - INFO - ✓ Fetched 192 valid readings
2025-10-18 02:00:01 - INFO - Generating predictions for next 24 hours...
2025-10-18 02:00:02 - INFO - ✓ Generated 24 predictions
2025-10-18 02:00:02 - INFO - ✓ Predictions uploaded to s3://bucket/gold/...
============================================================
✓ Prediction job completed successfully!
============================================================
```

#### Setting Up Daily Automation

**Using Cron (runs daily at 2:00 AM):**

```bash
# Edit crontab
crontab -e

# Add this line:
0 2 * * * /path/to/weather_app/models/run_predictions.sh
```

**Alternative: Systemd Timer (Linux)**

See `models/PREDICTIONS_README.md` for detailed systemd configuration.

#### Accessing Predictions

**From S3:**
```bash
# List predictions
aws s3 ls s3://your-bucket/gold/ --recursive

# Download prediction
aws s3 cp s3://your-bucket/gold/2025-10-18/2025-10-18T02-00-00Z.json -
```

**From Python:**
```python
import boto3
import json

s3 = boto3.client('s3')
response = s3.get_object(
    Bucket='your-bucket',
    Key='gold/2025-10-18/2025-10-18T02-00-00Z.json'
)
predictions = json.loads(response['Body'].read())

# Access predictions
for pred in predictions['predictions'][:5]:
    print(f"Hour {pred['hour_offset']}: {pred['predicted_temp_f']:.2f}°F")
```

### Model Files and Notebooks

**Notebooks** (in `models/` directory):
- `lstm-eda.ipynb` - Exploratory data analysis
- `lstm_pytorch.ipynb` - Model training and evaluation
- `export_lstm_to_onnx.ipynb` - ONNX conversion and benchmarking
- `example_usage.ipynb` - Usage examples

**Scripts:**
- `daily_predictions.py` - Main prediction script
- `run_predictions.sh` - Wrapper for cron execution
- `test_predictions.py` - Setup verification
- `weather_data_reader.py` - Utility for reading S3 data

**Documentation:**
- `PREDICTIONS_README.md` - Complete setup guide
- `SETUP_SUMMARY.md` - Quick start summary

### Future Enhancements

Potential improvements to the ML system:

- [ ] **Multi-variable predictions**: Humidity, pressure, dew point
- [ ] **Ensemble models**: Combine multiple model predictions
- [ ] **Confidence intervals**: Quantify prediction uncertainty
- [ ] **Transfer learning**: Fine-tune on recent data periodically
- [ ] **Attention mechanisms**: Improve long-range dependencies
- [ ] **External features**: Incorporate time of day, season, historical patterns
- [ ] **Real-time inference**: Update predictions more frequently
- [ ] **Model monitoring**: Track prediction accuracy over time

## Development

### Backend Development

```bash
cd backend

# Run with auto-reload
uv run uvicorn weather.api:app --reload

# Run tests (if available)
uv run pytest

# Generate mock data for testing
python generate_mock_data.py

# Backfill silver layer from bronze data
./quick-backfill.sh  # Interactive menu
# OR
python backfill_silver.py --days 7  # Last 7 days
python backfill_silver.py --days 1 --dry-run  # Preview only
```

See [BACKFILL_GUIDE.md](backend/BACKFILL_GUIDE.md) for detailed backfill documentation.

### Frontend Development

```bash
cd frontend

# Development mode
npm run dev

# Build for production
npm run build

# Run production build
npm start

# Linting
npm run lint
```

## Configuration

### Backend Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AWS_ACCESS_KEY_ID` | AWS access key | Required |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key | Required |
| `AWS_REGION` | AWS region | `us-west-2` |
| `S3_BUCKET` | S3 bucket name | Required |
| `S3_PREFIX` | S3 prefix for bronze layer | `samples` |
| `S3_SILVER_PREFIX` | S3 prefix for silver layer | `silver` |
| `SAMPLE_INTERVAL_SEC` | Seconds between readings | `900` (15 min) |

### Frontend Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | Backend API URL | `http://localhost:8000` |

## Deployment

### Backend (Raspberry Pi)

1. Copy deployment scripts to your Raspberry Pi:
   ```bash
   scp -r deploy/ pi@your-pi:/home/pi/weather_app/
   ```

2. Set up systemd service:
   ```bash
   ssh pi@your-pi
   cd weather_app/deploy
   chmod +x enableservice.sh
   ./enableservice.sh
   ```

3. Manage the service:
   ```bash
   sudo systemctl start weather
   sudo systemctl status weather
   sudo systemctl enable weather  # Start on boot
   ```

### Frontend (Vercel)

```bash
cd frontend
npx vercel
```

Or use GitHub integration for automatic deployments.

**Important:** Update CORS settings in `backend/src/weather/api.py` to include your production domain:

```python
allow_origins=["http://localhost:3000", "https://your-domain.vercel.app"]
```

## Monitoring

- **Backend Logs**: `journalctl -u weather -f` (on Raspberry Pi)
- **S3 Objects**: Use `backend/list_s3_objects.py` to view uploaded readings
- **Frontend**: Check browser console for API errors

## Troubleshooting

### Backend Issues

**"Sense HAT not found"**
- On development machines without hardware, the code uses `sense-emu`
- Edit `hat.py` to switch between real hardware and emulator

**"S3 upload error"**
- Verify AWS credentials are correct
- Check S3 bucket permissions (PutObject, GetObject, ListBucket)
- Ensure bucket exists and is in the correct region

**"No readings found in silver layer"**
- The silver layer may not have data yet if you just deployed
- Run backfill to populate: `./quick-backfill.sh`
- Or wait for new readings to be collected (every 15 minutes)

### Frontend Issues

**"Failed to load current conditions"**
- Ensure backend is running on the correct port
- Check `NEXT_PUBLIC_API_URL` in `.env.local`
- Verify CORS is configured in backend

**Charts not displaying**
- Ensure historical data exists in S3
- Check browser console for API errors
- Try a shorter time range first (e.g., 1 hour)

## Documentation

For detailed guides and documentation, see the `docs/` directory:

- **[PREDICTIONS_CHART.md](docs/PREDICTIONS_CHART.md)** - Temperature predictions visualization
- **[BACKFILL_GUIDE.md](docs/BACKFILL_GUIDE.md)** - Regenerating silver layer data
- **[DEPLOYMENT.md](docs/DEPLOYMENT.md)** - Production deployment guide
- **[DEVELOPMENT.md](docs/DEVELOPMENT.md)** - Development workflow
- **[RASPBERRY_PI_SETUP.md](docs/RASPBERRY_PI_SETUP.md)** - Initial Pi setup
- **[models/PREDICTIONS_README.md](models/PREDICTIONS_README.md)** - ML system documentation

## Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **boto3** - AWS SDK for Python
- **uvicorn** - ASGI server
- **sense-hat** - Raspberry Pi Sense HAT interface

### Frontend
- **Next.js 15** - React framework with App Router
- **TypeScript** - Type-safe JavaScript
- **Shadcn UI** - Component library built on Radix UI
- **Tailwind CSS** - Utility-first CSS framework
- **Recharts** - Charting library
- **date-fns** - Date utilities

### Machine Learning
- **PyTorch** - Deep learning framework for model training
- **ONNX Runtime** - Cross-platform inference engine
- **scikit-learn** - Data preprocessing and metrics
- **NumPy/Pandas** - Numerical computing and data manipulation
- **AWS Wrangler** - Pandas-like interface for AWS S3

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.
