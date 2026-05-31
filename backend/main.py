from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import base64
import cv2
import numpy as np
from paddleocr import PaddleOCR
import uvicorn
import urllib.parse
import requests
import os
import gzip
import urllib.request
import bubble_detector

app = FastAPI()

# Allow the browser extension to communicate with this server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Since it's a browser extension, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the workspace directory statically so we can access readers and images over HTTP (e.g. on mobile Chrome)
script_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.abspath(os.path.join(script_dir, ".."))
app.mount("/reader", StaticFiles(directory=repo_root, html=True), name="reader")

# Initialize OCR with PP-OCRv4 mobile model which is significantly faster and highly accurate on CPU
ocr = PaddleOCR(use_textline_orientation=True, lang='ch', enable_mkldnn=False, ocr_version='PP-OCRv4')

# Google Vision OCR Helpers
def get_google_api_key(key_name="GOOGLE_VISION_API_KEY"):
    api_key = os.environ.get(key_name)
    if api_key:
        return api_key
    
    # Try reading from a local .env file in backend/
    env_paths = [".env", "backend/.env"]
    for path in env_paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.startswith(f"{key_name}="):
                            return line.split("=", 1)[1].strip().strip('"').strip("'")
            except Exception:
                pass
    return None

def get_google_translation_key():
    for name in ["GOOGLE_TRANTE_API_KEY", "GOOGLE_TRANSLATE_API_KEY", "GOOGLE_TRANSLATION_API_KEY", "GOOGLE_VISION_API_KEY"]:
        key = get_google_api_key(name)
        if key:
            return key
    return None

def cv2_to_base64(img) -> str:
    _, buffer = cv2.imencode('.png', img)
    img_base64 = base64.b64encode(buffer).decode('utf-8')
    return img_base64

def run_google_vision_ocr(image_base64: str, api_key: str) -> str:
    if "," in image_base64:
        image_base64 = image_base64.split(",")[1]
        
    url = f"https://vision.googleapis.com/v1/images:annotate?key={api_key}"
    payload = {
        "requests": [
            {
                "image": {
                    "content": image_base64
                },
                "features": [
                    {
                        "type": "TEXT_DETECTION"
                    }
                ]
            }
        ]
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            res_data = response.json()
            responses = res_data.get("responses", [])
            if responses and "textAnnotations" in responses[0]:
                annotations = responses[0]["textAnnotations"]
                if annotations:
                    return annotations[0].get("description", "")
            print("Google Vision API returned empty annotations.")
        else:
            print(f"Google Vision API error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"Google Vision request failed: {e}")
    return ""

# CC-CEDICT Database Loading & Parsing
cedict = {}

def load_cedict():
    global cedict
    local_gz = "backend/cedict_1_0_ts_utf-8_mdbg.txt.gz"
    local_txt = "backend/cedict_ts.u8"
    url = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
    
    if not os.path.exists(local_txt):
        print(f"Downloading CC-CEDICT from {url}...")
        try:
            req = urllib.request.Request(
                url, 
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req) as response:
                with open(local_gz, 'wb') as out_file:
                    out_file.write(response.read())
            print("Downloaded CC-CEDICT. Unzipping...")
            with gzip.open(local_gz, 'rb') as f_in:
                with open(local_txt, 'wb') as f_out:
                    f_out.write(f_in.read())
            os.remove(local_gz)
            print("Unzipped CC-CEDICT successfully.")
        except Exception as e:
            print(f"Failed to download CC-CEDICT: {e}")
            if os.path.exists(local_gz):
                os.remove(local_gz)
            return
            
    print("Parsing CC-CEDICT...")
    try:
        with open(local_txt, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                parts = line.strip().split(" ")
                if len(parts) < 3:
                    continue
                trad = parts[0]
                simp = parts[1]
                rest = " ".join(parts[2:])
                if "[" not in rest or "]" not in rest:
                    continue
                pinyin_start = rest.find("[") + 1
                pinyin_end = rest.find("]")
                pinyin = rest[pinyin_start:pinyin_end]
                def_start = rest.find("/") + 1
                def_end = rest.rfind("/")
                definitions_str = rest[def_start:def_end]
                definitions = [d.strip() for d in definitions_str.split("/") if d.strip()]
                
                entry = {
                    "traditional": trad,
                    "simplified": simp,
                    "pinyin": pinyin,
                    "definitions": definitions
                }
                
                if simp not in cedict:
                    cedict[simp] = []
                cedict[simp].append(entry)
                
                if trad not in cedict and trad != simp:
                    cedict[trad] = []
                    cedict[trad].append(entry)
        print(f"CC-CEDICT loaded successfully. Total entries: {len(cedict)}")
    except Exception as e:
        print(f"Error loading CC-CEDICT: {e}")

# Load CC-CEDICT on startup
load_cedict()

def segment_and_lookup(text: str, max_word_len: int = 6) -> list:
    words = []
    i = 0
    text_len = len(text)
    
    while i < text_len:
        char = text[i]
        # Punctuation / spaces / newlines
        if not char.strip() or char in "，。！？；：、“”（）[]{}<>:,.!?()\"' \n\r\t":
            words.append({
                "word": char,
                "is_punctuation": True
            })
            i += 1
            continue
            
        matched = False
        for length in range(min(max_word_len, text_len - i), 0, -1):
            substring = text[i:i+length]
            if substring in cedict:
                entry = cedict[substring][0]
                words.append({
                    "word": substring,
                    "pinyin": entry["pinyin"],
                    "definitions": entry["definitions"],
                    "is_punctuation": False
                })
                i += length
                matched = True
                break
                
        if not matched:
            words.append({
                "word": char,
                "pinyin": "unknown",
                "definitions": ["No definition found"],
                "is_punctuation": False
            })
            i += 1
            
    return words

def translate_zh_to_en(text: str) -> str:
    if not text.strip():
        return ""
        
    api_key = get_google_translation_key()
    if api_key:
        print("Using Google Cloud Translation API...")
        try:
            url = f"https://translation.googleapis.com/language/translate/v2?key={api_key}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "q": [text],
                "target": "en",
                "source": "zh-CN",
                "format": "text"
            }
            res = requests.post(url, json=payload, headers=headers, timeout=10)
            if res.status_code == 200:
                data = res.json()
                translations = data.get("data", {}).get("translations", [])
                if translations:
                    return translations[0].get("translatedText", "")
        except Exception as e:
            print(f"Google Cloud Translation request failed: {e}. Falling back to free API...")
            
    # Fallback to free Translate API
    try:
        encoded_text = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=zh-CN&tl=en&dt=t&q={encoded_text}"
        res = requests.get(url, timeout=5)
        if res.status_code == 200:
            data = res.json()
            translation = "".join([part[0] for part in data[0] if part[0]])
            return translation
    except Exception as e:
        print(f"Translation error: {e}")
    return "Translation failed."

class OCRRequest(BaseModel):
    image: str
    rect: dict

@app.post("/ocr")
async def process_ocr(request: OCRRequest):
    try:
        # Extract base64 image data from the Data URL (e.g., "data:image/png;base64,iVBORw...")
        if "," in request.image:
            image_data = request.image.split(",")[1]
        else:
            image_data = request.image
            
        img_bytes = base64.b64decode(image_data)
        
        # Convert to numpy array for OpenCV
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        # Crop the image using the rectangle provided by the extension
        # dpr is devicePixelRatio, important for high DPI screens
        r = request.rect
        dpr = r.get('dpr', 1.0)
        x = int(r['x'] * dpr)
        y = int(r['y'] * dpr)
        w = int(r['width'] * dpr)
        h = int(r['height'] * dpr)
        
        # Prevent out of bounds
        max_h, max_w = img.shape[:2]
        
        is_click = w < 5 or h < 5
        bubble_rect = None
        
        if is_click:
            print(f"Click gesture detected at ({x}, {y}). Searching for speech bubble...")
            found_bubble = bubble_detector.find_bubble_at_point(img, x, y)
            if found_bubble:
                bx, by, bw, bh = found_bubble
                print(f"Found speech bubble at: x={bx}, y={by}, w={bw}, h={bh}")
                cropped_img = img[by:by+bh, bx:bx+bw]
                bubble_rect = {
                    "x": bx / dpr,
                    "y": by / dpr,
                    "width": bw / dpr,
                    "height": bh / dpr
                }
            else:
                print("No speech bubble found at click coordinate. Falling back to default region.")
                # Fallback to a 200x200 crop centered on the click
                bx = max(0, x - 100)
                by = max(0, y - 100)
                bw = min(200, max_w - bx)
                bh = min(200, max_h - by)
                cropped_img = img[by:by+bh, bx:bx+bw]
                bubble_rect = {
                    "x": bx / dpr,
                    "y": by / dpr,
                    "width": bw / dpr,
                    "height": bh / dpr
                }
        else:
            x_end = min(x + w, max_w)
            y_end = min(y + h, max_h)
            x = max(0, x)
            y = max(0, y)
            cropped_img = img[y:y_end, x:x_end]
            
        if cropped_img is None or cropped_img.size == 0:
            print("Error: Cropped image is empty.")
            return {"text": "", "error": "Empty selection"}

        # DEBUG: Save cropped image to see what we are OCRing
        cv2.imwrite("debug_crop.png", cropped_img)
        print(f"Saved debug_crop.png ({cropped_img.shape})")
        
        # Check if Google Vision API key is available
        google_api_key = get_google_api_key()
        full_text = ""
        
        if google_api_key:
            print("Using Google Cloud Vision OCR...")
            cropped_b64 = cv2_to_base64(cropped_img)
            full_text = run_google_vision_ocr(cropped_b64, google_api_key)
            if full_text:
                print("Google Cloud Vision OCR successful.")
            else:
                print("Google Cloud Vision OCR failed/empty. Falling back to local PaddleOCR...")
        else:
            print("Google Cloud Vision API key not found. Falling back to local PaddleOCR...")
            
        if not full_text:
            # Run PaddleOCR on the cropped region
            # Preprocessing to improve accuracy for Manga/Manhua
            # 1. Convert to grayscale for better contrast analysis
            gray = cv2.cvtColor(cropped_img, cv2.COLOR_BGR2GRAY)
            
            # 2. Normalize to improve contrast
            gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
            
            # 3. Rescale image if it's too small (OCR works better on larger text)
            height, width = gray.shape
            if height < 200 or width < 200:
                scale = max(2, 300 // min(height, width))
                gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)
                
            # 4. Adaptive thresholding to clean up the background (manga often has screentones)
            # We use a simple Otsu thresholding here
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # 5. PaddleOCR 3.x requires 3-channel images (BGR/RGB)
            processed_img = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
            
            # 6. Add a generous white border (helps with text detection at edges)
            processed_img = cv2.copyMakeBorder(processed_img, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=[255, 255, 255])
            
            # DEBUG: Save preprocessed image
            cv2.imwrite("debug_preprocessed.png", processed_img)
            
            try:
                # PaddleOCR 3.x requires 3-channel images (BGR/RGB)
                result = ocr.ocr(processed_img)
            except Exception as ocr_err:
                print(f"PaddleOCR error: {ocr_err}")
                return {"text": "", "error": f"OCR Engine Error: {str(ocr_err)}"}
            
            # Extract the detected text
            text_lines = []
            if result:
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
                    
            # For Manhua, we might want to join without spaces, or with newlines
            full_text = "\n".join(text_lines)
            print(f"PaddleOCR successful. Detected {len(text_lines)} lines.")
            
        # Translate to English (removing newlines to allow better sentence translation)
        cleaned_text = full_text.replace("\n", "")
        translation = translate_zh_to_en(cleaned_text)
        print(f"Translation successful: {translation}")
        
        # CC-CEDICT Chinese segmentation and dictionary lookup
        words = segment_and_lookup(cleaned_text)
        
        return {"text": full_text, "translation": translation, "words": words, "bubble_rect": bubble_rect}
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error during OCR processing: {e}")
        return {"text": "", "error": str(e)}

if __name__ == "__main__":
    print("Starting PaddleOCR Server on http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
