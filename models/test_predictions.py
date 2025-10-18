#!/usr/bin/env python3
"""
Test script to verify the prediction system is set up correctly.

Usage:
    python test_predictions.py
"""

import os
import sys
from pathlib import Path

def test_file_exists(filepath: str, description: str) -> bool:
    """Test if a file exists."""
    path = Path(filepath)
    if path.exists():
        print(f"✓ {description}: {filepath}")
        return True
    else:
        print(f"✗ {description} MISSING: {filepath}")
        return False

def test_env_var(var_name: str) -> bool:
    """Test if an environment variable is set."""
    value = os.getenv(var_name)
    if value:
        masked = value[:4] + "****" if len(value) > 4 else "****"
        print(f"✓ Environment variable {var_name}: {masked}")
        return True
    else:
        print(f"✗ Environment variable {var_name} NOT SET")
        return False

def test_python_imports() -> bool:
    """Test if required Python packages are installed."""
    required_packages = [
        ("numpy", "NumPy"),
        ("pandas", "Pandas"),
        ("sklearn", "scikit-learn"),
        ("joblib", "joblib"),
        ("onnxruntime", "ONNX Runtime"),
        ("boto3", "Boto3"),
        ("awswrangler", "AWS Wrangler")
    ]
    
    all_success = True
    for package_name, display_name in required_packages:
        try:
            __import__(package_name)
            print(f"✓ {display_name} installed")
        except ImportError:
            print(f"✗ {display_name} NOT INSTALLED (pip install {package_name})")
            all_success = False
    
    return all_success

def main():
    """Run all tests."""
    print("=" * 60)
    print("Testing Prediction System Setup")
    print("=" * 60)
    print()
    
    script_dir = Path(__file__).parent
    
    # Test model files
    print("1. Checking Model Files:")
    print("-" * 40)
    files_ok = all([
        test_file_exists(
            script_dir / "lstm_temperature_model.onnx",
            "ONNX model"
        ),
        test_file_exists(
            script_dir / "temperature_scaler.pkl",
            "Temperature scaler"
        ),
        test_file_exists(
            script_dir / "deployment_config.json",
            "Deployment config"
        ),
        test_file_exists(
            script_dir / "daily_predictions.py",
            "Prediction script"
        ),
        test_file_exists(
            script_dir / "run_predictions.sh",
            "Wrapper script"
        )
    ])
    print()
    
    # Test environment variables
    print("2. Checking Environment Variables:")
    print("-" * 40)
    
    # Try to load .env file if it exists
    env_file = script_dir / ".env"
    backend_env = script_dir.parent / "backend" / "src" / "weather" / ".env"
    
    if env_file.exists():
        print(f"Found .env file: {env_file}")
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file)
        except ImportError:
            print("  (python-dotenv not installed, skipping auto-load)")
    elif backend_env.exists():
        print(f"Found backend .env file: {backend_env}")
        try:
            from dotenv import load_dotenv
            load_dotenv(backend_env)
        except ImportError:
            print("  (python-dotenv not installed, skipping auto-load)")
    else:
        print("No .env file found, checking environment variables...")
    
    env_ok = all([
        test_env_var("AWS_ACCESS_KEY_ID"),
        test_env_var("AWS_SECRET_ACCESS_KEY"),
    ])
    
    # Optional vars
    test_env_var("AWS_REGION")
    test_env_var("S3_BUCKET")
    print()
    
    # Test Python packages
    print("3. Checking Python Dependencies:")
    print("-" * 40)
    deps_ok = test_python_imports()
    print()
    
    # Summary
    print("=" * 60)
    print("Summary:")
    print("=" * 60)
    
    if files_ok and env_ok and deps_ok:
        print("✓ ALL TESTS PASSED!")
        print()
        print("You can now:")
        print("  1. Test manually: python daily_predictions.py")
        print("  2. Set up cron job: See PREDICTIONS_README.md")
        print()
        return 0
    else:
        print("✗ SOME TESTS FAILED")
        print()
        print("Please fix the issues above before running predictions.")
        print("See PREDICTIONS_README.md for setup instructions.")
        print()
        return 1

if __name__ == "__main__":
    sys.exit(main())

