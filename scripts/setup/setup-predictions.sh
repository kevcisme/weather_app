#!/bin/bash
# Setup script for daily weather predictions on Raspberry Pi
# This installs the systemd timer to run predictions daily at 2 AM

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"

echo "========================================"
echo "Setting up Weather Predictions Service"
echo "========================================"

# Check we're running on the Pi
if [ ! -d "/home/pi/apps/weather_app" ]; then
    echo "Error: This script should be run on the Raspberry Pi"
    echo "Expected path: /home/pi/apps/weather_app"
    exit 1
fi

# Check that models directory exists with required files
MODELS_DIR="/home/pi/apps/weather_app/models"
if [ ! -f "$MODELS_DIR/lstm_temperature_model.onnx" ]; then
    echo "Error: ONNX model not found at $MODELS_DIR/lstm_temperature_model.onnx"
    echo "Please ensure the model files are deployed to the Pi"
    exit 1
fi

if [ ! -f "$MODELS_DIR/temperature_scaler.pkl" ]; then
    echo "Error: Scaler not found at $MODELS_DIR/temperature_scaler.pkl"
    exit 1
fi

if [ ! -f "$MODELS_DIR/deployment_config.json" ]; then
    echo "Error: Config not found at $MODELS_DIR/deployment_config.json"
    exit 1
fi

# Check .env file exists
ENV_FILE="/home/pi/apps/weather_app/backend/src/weather/.env"
if [ ! -f "$ENV_FILE" ]; then
    echo "Error: Environment file not found at $ENV_FILE"
    echo "Please configure AWS credentials first"
    exit 1
fi

echo "✓ All required files found"

# Install Python dependencies for predictions if needed
echo ""
echo "Installing prediction dependencies..."
cd /home/pi/apps/weather_app/backend
/home/pi/.local/bin/uv sync

# Also need to ensure onnxruntime is available
echo "Ensuring onnxruntime is installed..."
/home/pi/.local/bin/uv pip install onnxruntime joblib

echo "✓ Dependencies installed"

# Copy service and timer files
echo ""
echo "Installing systemd service and timer..."
CONFIG_DIR="/home/pi/apps/weather_app/scripts/deploy/config"

sudo cp "$CONFIG_DIR/weather-predictions.service" /etc/systemd/system/
sudo cp "$CONFIG_DIR/weather-predictions.timer" /etc/systemd/system/

# Reload systemd
sudo systemctl daemon-reload

# Enable the timer (not the service - the timer triggers the service)
sudo systemctl enable weather-predictions.timer
sudo systemctl start weather-predictions.timer

echo "✓ Timer installed and started"

# Verify timer is scheduled
echo ""
echo "========================================"
echo "Timer Status:"
echo "========================================"
systemctl status weather-predictions.timer --no-pager || true

echo ""
echo "Next scheduled run:"
systemctl list-timers weather-predictions.timer --no-pager

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "The prediction job will run automatically at 2:00 AM daily."
echo ""
echo "Useful commands:"
echo "  • Check timer status: systemctl status weather-predictions.timer"
echo "  • View upcoming runs: systemctl list-timers weather-predictions.timer"
echo "  • Run manually now:   sudo systemctl start weather-predictions.service"
echo "  • View logs:          journalctl -u weather-predictions -f"
echo "  • View last run:      journalctl -u weather-predictions --since today"
echo ""

