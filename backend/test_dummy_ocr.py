
import requests
import base64
import json

def test_backend_ocr():
    # Create a dummy small image (1x1 white pixel)
    # This is just to test if the endpoint is reachable and handles the request structure
    dummy_image_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    data_url = f"data:image/png;base64,{dummy_image_b64}"
    
    payload = {
        "image": data_url,
        "rect": {
            "x": 0,
            "y": 0,
            "width": 1,
            "height": 1,
            "dpr": 1.0
        }
    }
    
    try:
        response = requests.post("http://localhost:8000/ocr", json=payload)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_backend_ocr()
