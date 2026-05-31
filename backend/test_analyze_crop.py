
import cv2
from paddleocr import PaddleOCR
import sys

# Force output to utf-8
sys.stdout.reconfigure(encoding='utf-8')

def analyze_crop():
    print("Initializing PaddleOCR...")
    ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=False)
    
    img = cv2.imread("backend/debug_crop.png")
    if img is None:
        print("Could not read backend/debug_crop.png")
        return
        
    print(f"Loaded debug_crop.png of shape {img.shape}")
    
    # Let's run raw OCR
    res_raw = ocr.ocr(img)
    print(f"Raw OCR result: {res_raw}")
    
    # Now let's try the preprocessing we have in main.py
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
    
    height, width = gray.shape
    if height < 200 or width < 200:
        scale = max(2, 300 // min(height, width))
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)
        
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    processed_img = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    processed_img = cv2.copyMakeBorder(processed_img, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=[255, 255, 255])
    
    print(f"Processed image shape: {processed_img.shape}")
    res_proc = ocr.ocr(processed_img)
    
    # Test robust parser
    def parse_result(result):
        text_lines = []
        if not result:
            return text_lines
        
        # Format B: Dictionary structure (PaddleOCR 3.x / PaddleX)
        if isinstance(result[0], dict):
            print("Detected dict-based OCR result format.")
            if 'rec_texts' in result[0]:
                text_lines = result[0]['rec_texts']
        # Format A: Legacy list-of-lists structure
        elif isinstance(result[0], list):
            print("Detected list-of-lists OCR result format.")
            for line in result[0]:
                if line and len(line) > 1 and isinstance(line[1], (tuple, list)):
                    text_content = line[1][0]
                    text_lines.append(text_content)
        return text_lines
        
    print(f"Parsed Raw Result: {parse_result(res_raw)}")
    print(f"Parsed Processed Result: {parse_result(res_proc)}")

if __name__ == "__main__":
    analyze_crop()
