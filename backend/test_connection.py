import base64
import requests
import json

def test_ocr():
    # We'll use a dummy base64 string or an actual image if we had one.
    # Since we want to test the connection and the PaddleOCR initialization:
    url = "http://localhost:8000/ocr"
    
    # Just a 1x1 black pixel in PNG base64
    dummy_image = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    
    payload = {
        "image": dummy_image,
        "rect": {
            "x": 0,
            "y": 0,
            "width": 1,
            "height": 1,
            "dpr": 1.0
        }
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_ocr()
