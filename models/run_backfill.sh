#!/bin/bash
# Quick backfill script with environment setup
# Usage: ./run_backfill.sh [days]

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Default to 7 days if not specified
DAYS=${1:-7}

echo "=========================================="
echo "Backfill Predictions Script"
echo "=========================================="
echo "Backfilling last $DAYS days"
echo ""

# Load environment variables if .env file exists
if [ -f "$SCRIPT_DIR/.env" ]; then
    echo "Loading environment from .env file..."
    export $(cat .env | grep -v '^#' | xargs)
elif [ -f "$SCRIPT_DIR/../backend/src/weather/.env" ]; then
    echo "Loading environment from backend .env file..."
    export $(cat "$SCRIPT_DIR/../backend/src/weather/.env" | grep -v '^#' | xargs)
fi

# Check for required environment variables
if [ -z "$AWS_ACCESS_KEY_ID" ] || [ -z "$AWS_SECRET_ACCESS_KEY" ]; then
    echo "Error: AWS credentials not found in environment"
    echo "Please set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY"
    exit 1
fi

echo "Checking dependencies..."
if ! python3 -c "import numpy, pandas, onnxruntime, boto3, awswrangler" 2>/dev/null; then
    echo ""
    echo "ERROR: Required Python packages not installed!"
    echo ""
    echo "Please install dependencies first:"
    echo "  pip install -r requirements-predictions.txt"
    echo ""
    echo "Or if using conda:"
    echo "  conda create -n weather-predictions python=3.11"
    echo "  conda activate weather-predictions"
    echo "  pip install -r requirements-predictions.txt"
    echo ""
    exit 1
fi

echo "✓ Dependencies installed"
echo ""

# First do a dry run
echo "Running dry-run to preview..."
echo ""
python3 backfill_predictions.py --days $DAYS --dry-run

echo ""
echo "=========================================="
read -p "Continue with actual backfill? (y/N): " -n 1 -r
echo ""
echo "=========================================="

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "Starting backfill..."
    python3 backfill_predictions.py --days $DAYS
    
    EXIT_CODE=$?
    
    if [ $EXIT_CODE -eq 0 ]; then
        echo ""
        echo "=========================================="
        echo "✓ Backfill completed successfully!"
        echo "=========================================="
        echo ""
        echo "Verify results with:"
        echo "  aws s3 ls s3://\$S3_BUCKET/gold/ --recursive"
    else
        echo ""
        echo "=========================================="
        echo "✗ Backfill failed with exit code $EXIT_CODE"
        echo "=========================================="
    fi
    
    exit $EXIT_CODE
else
    echo "Backfill cancelled."
    exit 0
fi

