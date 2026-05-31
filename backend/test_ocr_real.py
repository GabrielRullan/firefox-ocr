import base64
import requests
import json
import cv2
import numpy as np
import os

def test_ocr_with_image(image_path):
    url = "http://localhost:8000/ocr"
    
    if not os.path.exists(image_path):
        print(f"File not found: {image_path}")
        return

    with open(image_path, "rb") as f:
        img_bytes = f.read()
    
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    # Crop to where the text is (adjusting based on visual inspection of debug_crop.png)
    # The text box is centered horizontally.
    h, w = img.shape[:2]
    crop_x, crop_y = 900, 100
    crop_w, crop_h = 500, 500
    img = img[crop_y:crop_y+crop_h, crop_x:crop_x+crop_w]
    _, buffer = cv2.imencode('.png', img)
    img_bytes = buffer.tobytes()
    
    base64_image = "data:image/png;base64," + base64.b64encode(img_bytes).decode('utf-8')
    
    payload = {
        "image": base64_image,
        "rect": {
            "x": 0,
            "y": 0,
            "width": crop_w,
            "height": crop_h,
            "dpr": 1.0
        }
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"Status Code: {response.status_code}")
        result = response.json()
        print(f"Detected Text:\n{result.get('text', '')}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    img_path = r"C:\Users\gabri\.gemini\antigravity\brain\588b41a7-20fa-45ea-bdfe-5409c2ddf958\manga_sample_1778826666875.png"
    test_ocr_with_image(img_path)
