
from paddleocr import PaddleOCR
import time
import numpy as np

def test_ocr_versions():
    print("Testing with ocr_version='PP-OCRv4'...")
    try:
        start_time = time.time()
        # use_angle_cls=False, enable_mkldnn=False
        ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=False, ocr_version='PP-OCRv4')
        init_time = time.time() - start_time
        print(f"Initialization took {init_time:.2f} seconds.")
        
        # Test OCR speed
        img = np.ones((200, 200, 3), dtype=np.uint8) * 255
        
        # Warmup
        ocr.ocr(img)
        
        # Real run
        start_time = time.time()
        result = ocr.ocr(img)
        ocr_time = time.time() - start_time
        print(f"PP-OCRv4 run took {ocr_time:.2f} seconds.")
        print(f"Result: {result}")
        
    except Exception as e:
        print(f"PP-OCRv4 failed: {e}")

if __name__ == "__main__":
    test_ocr_versions()
