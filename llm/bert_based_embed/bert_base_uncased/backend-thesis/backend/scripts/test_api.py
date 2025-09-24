import requests
import json
from pprint import pprint

def test_api():
    """Test the FastAPI endpoints"""
    
    # Base URL for the API
    base_url = "http://localhost:8000"  # Use localhost, not 0.0.0.0
    api_prefix = "/api/v1"
    
    print("\n=== Testing Book Recommendation API ===")
    print(f"Connecting to: {base_url}")
    
    # Test the root endpoint
    print("\n--- Testing root endpoint ---")
    response = requests.get(f"{base_url}/")
    print(f"Status code: {response.status_code}")
    pprint(response.json())
    
    # Test the health check endpoint
    print("\n--- Testing health check ---")
    response = requests.get(f"{base_url}{api_prefix}/health")
    print(f"Status code: {response.status_code}")
    pprint(response.json())
    
    # Test the books endpoint
    print("\n--- Testing books endpoint ---")
    response = requests.get(f"{base_url}{api_prefix}/books/")
    print(f"Status code: {response.status_code}")
    pprint(response.json())
    
    # Test the recommendation endpoint
    print("\n--- Testing recommendation endpoint ---")
    payload = {
        "query": "A book about love and tragedy",
        "num_results": 2
    }
    response = requests.post(
        f"{base_url}{api_prefix}/recommendations/", 
        json=payload
    )
    print(f"Status code: {response.status_code}")
    pprint(response.json())

if __name__ == "__main__":
    test_api()
