
from paddleocr import PaddleOCR
import cv2
import numpy as np

def test_result_format():
    print("Initializing PaddleOCR...")
    ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=False)
    
    img = np.ones((100, 100, 3), dtype=np.uint8) * 255
    cv2.putText(img, "OK", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    
    print("Running OCR...")
    result = ocr.ocr(img)
    print(f"Result type: {type(result)}")
    print(f"Result: {result}")
    
    if result and result[0]:
        for line in result[0]:
            print(f"Line: {line}")
            print(f"Text: {line[1][0]}")

if __name__ == "__main__":
    test_result_format()
