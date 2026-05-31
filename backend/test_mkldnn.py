
from paddleocr import PaddleOCR
import time
import numpy as np

def test_mkldnn():
    print("Testing with enable_mkldnn=True...")
    try:
        start_time = time.time()
        ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=True)
        init_time = time.time() - start_time
        print(f"Initialization took {init_time:.2f} seconds.")
        
        # Test OCR speed
        img = np.ones((200, 200, 3), dtype=np.uint8) * 255
        
        start_time = time.time()
        result = ocr.ocr(img)
        ocr_time = time.time() - start_time
        print(f"OCR run took {ocr_time:.2f} seconds.")
        print("enable_mkldnn=True works successfully!")
        
    except Exception as e:
        print(f"enable_mkldnn=True failed: {e}")

if __name__ == "__main__":
    test_mkldnn()
