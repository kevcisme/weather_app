#!/usr/bin/env python3
"""
Quick test script for the predictions endpoint.
Run this after starting the backend to verify the endpoint works.
"""

import requests
import json

def test_predictions_endpoint():
    """Test the /predictions/latest endpoint."""
    
    url = "http://localhost:8000/predictions/latest"
    
    print("Testing predictions endpoint...")
    print(f"URL: {url}")
    print("-" * 60)
    
    try:
        response = requests.get(url, timeout=10)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Time: {response.elapsed.total_seconds():.2f}s")
        print()
        
        if response.status_code == 200:
            data = response.json()
            
            print("Response Structure:")
            print(f"  prediction_timestamp: {data.get('prediction_timestamp')}")
            print(f"  model_version: {data.get('model_version')}")
            print(f"  prediction_horizon_hours: {data.get('prediction_horizon_hours')}")
            print(f"  backfilled: {data.get('backfilled')}")
            print(f"  error: {data.get('error')}")
            print(f"  predictions count: {len(data.get('predictions', []))}")
            
            predictions = data.get('predictions', [])
            if predictions:
                print()
                print("First prediction:")
                print(json.dumps(predictions[0], indent=2))
                print()
                print("Last prediction:")
                print(json.dumps(predictions[-1], indent=2))
            else:
                print()
                print("⚠️  No predictions found (backfill in progress)")
                if data.get('error'):
                    print(f"   Error message: {data['error']}")
            
            print()
            print("✓ Endpoint is working correctly!")
            
        else:
            print(f"✗ Unexpected status code: {response.status_code}")
            print(f"Response: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("✗ Connection failed!")
        print("  Make sure the backend is running:")
        print("  cd backend && uvicorn weather.api:app --reload")
        
    except Exception as e:
        print(f"✗ Error: {e}")

if __name__ == "__main__":
    test_predictions_endpoint()

