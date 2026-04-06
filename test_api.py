"""
Test script for Cleft Lip Prediction API
Run this after starting the FastAPI server to verify everything works
"""

import requests
import json
from pathlib import Path

# Configuration
API_BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint"""
    print("\n" + "="*50)
    print("Testing Health Endpoint")
    print("="*50)
    
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_root():
    """Test root endpoint"""
    print("\n" + "="*50)
    print("Testing Root Endpoint")
    print("="*50)
    
    try:
        response = requests.get(f"{API_BASE_URL}/")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_classes():
    """Test classes endpoint"""
    print("\n" + "="*50)
    print("Testing Classes Endpoint")
    print("="*50)
    
    try:
        response = requests.get(f"{API_BASE_URL}/classes")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_prediction(image_path: str):
    """Test prediction endpoint with an image"""
    print("\n" + "="*50)
    print("Testing Prediction Endpoint")
    print("="*50)
    
    if not Path(image_path).exists():
        print(f"❌ Image not found: {image_path}")
        print("Please provide a valid image path")
        return False
    
    try:
        with open(image_path, 'rb') as f:
            files = {'file': (Path(image_path).name, f, 'image/jpeg')}
            response = requests.post(f"{API_BASE_URL}/predict", files=files)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def run_all_tests(image_path: str = None):
    """Run all API tests"""
    print("\n" + "🚀 "*25)
    print("Starting API Tests")
    print("🚀 "*25)
    
    results = {
        "Root Endpoint": test_root(),
        "Health Endpoint": test_health(),
        "Classes Endpoint": test_classes(),
    }
    
    if image_path:
        results["Prediction Endpoint"] = test_prediction(image_path)
    else:
        print("\n⚠️  No image path provided. Skipping prediction test.")
        print("To test prediction, provide an image path:")
        print("python test_api.py path/to/image.jpg")
    
    # Summary
    print("\n" + "="*50)
    print("Test Summary")
    print("="*50)
    for test_name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    total = len(results)
    passed = sum(results.values())
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return all(results.values())

if __name__ == "__main__":
    import sys
    
    # Get image path from command line arguments if provided
    image_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    # Run tests
    success = run_all_tests(image_path)
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)