import os
import sys
import shutil
import zipfile
import json
import argparse
import webbrowser
import urllib.parse
import urllib.request
import gzip
import requests
import cv2
import numpy as np
from paddleocr import PaddleOCR
import bubble_detector
import base64

# Reconfigure stdout to support UTF-8 printing
sys.stdout.reconfigure(encoding='utf-8')

# Language mappings
PADDLE_LANG_MAP = {
    'ch': 'ch',
    'zh': 'ch',
    'zh-cn': 'ch',
    'ja': 'japan',
    'japan': 'japan',
    'en': 'en'
}

TRANSLATE_LANG_MAP = {
    'ch': 'zh-CN',
    'zh': 'zh-CN',
    'zh-cn': 'zh-CN',
    'ja': 'ja',
    'japan': 'ja',
    'en': 'en'
}

# CC-CEDICT Lookup
cedict = {}

def load_cedict(script_dir):
    global cedict
    local_txt = os.path.join(script_dir, "cedict_ts.u8")
    local_gz = os.path.join(script_dir, "cedict_1_0_ts_utf-8_mdbg.txt.gz")
    url = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
    
    if not os.path.exists(local_txt):
        print(f"Dictionary file not found at {local_txt}. Downloading from {url}...")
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
            return False
            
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
        return True
    except Exception as e:
        print(f"Error loading CC-CEDICT: {e}")
        return False

def segment_and_lookup(text, max_word_len=6):
    words = []
    i = 0
    text_len = len(text)
    
    while i < text_len:
        char = text[i]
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

def get_google_api_key(script_dir, key_name):
    # Check env variables first
    val = os.environ.get(key_name)
    if val:
        return val
            
    # Read .env file into a dict
    keys = {}
    env_paths = [os.path.join(script_dir, ".env"), ".env"]
    for path in env_paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("#") or not line or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        keys[k.strip()] = v.strip().strip('"').strip("'")
            except Exception:
                pass
                
    if key_name in keys:
        return keys[key_name]
            
    return None

def run_google_vision_ocr_detailed(img, api_key):
    try:
        _, buffer = cv2.imencode('.png', img)
        image_base64 = base64.b64encode(buffer).decode('utf-8')
    except Exception as e:
        print(f"  Failed to encode image to base64: {e}")
        return None

    url = f"https://vision.googleapis.com/v1/images:annotate?key={api_key}"
    payload = {
        "requests": [
            {
                "image": {
                    "content": image_base64
                },
                "features": [
                    {
                        "type": "DOCUMENT_TEXT_DETECTION"
                    }
                ]
            }
        ]
    }
    
    try:
        res = requests.post(url, json=payload, timeout=15)
        if res.status_code != 200:
            print(f"  Google Vision API error {res.status_code}: {res.text}")
            return None
            
        res_data = res.json()
        responses = res_data.get("responses", [])
        if not responses or "fullTextAnnotation" not in responses[0]:
            print("  No text annotations returned from Google Vision.")
            return []
            
        annotation = responses[0].get("fullTextAnnotation", {})
        pages = annotation.get("pages", [])
        
        parsed_lines = []
        for page in pages:
            for block in page.get("blocks", []):
                for paragraph in block.get("paragraphs", []):
                    words_text = []
                    for word in paragraph.get("words", []):
                        word_text = "".join([symbol.get("text", "") for symbol in word.get("symbols", [])])
                        words_text.append(word_text)
                    
                    paragraph_text = "".join(words_text)
                    if not paragraph_text.strip():
                        continue
                        
                    poly = paragraph.get("boundingBox", {})
                    vertices = poly.get("vertices", [])
                    box = [[v.get("x", 0), v.get("y", 0)] for v in vertices]
                    while len(box) < 4:
                        box.append([0, 0])
                        
                    confidence = 0.95
                    if "confidence" in paragraph:
                        confidence = float(paragraph["confidence"])
                        
                    parsed_lines.append({
                        "box": box,
                        "text": paragraph_text,
                        "confidence": confidence
                    })
        return parsed_lines
    except Exception as e:
        print(f"  Google Vision OCR request failed: {e}")
        return None

def translate_text_batch(texts, src_lang, dest_lang='en', api_key=None):
    if not texts:
        return []
        
    # Filter out empty or whitespace-only texts, but keep track of indices to restore them
    valid_requests = []
    for idx, t in enumerate(texts):
        if t.strip() and src_lang != dest_lang:
            valid_requests.append((idx, t))
            
    if not valid_requests:
        return [t if src_lang == dest_lang else "" for t in texts]
        
    results = [""] * len(texts)
    
    if api_key:
        print(f"  Translating {len(valid_requests)} lines in batch using Google Cloud Translation API...")
        try:
            url = f"https://translation.googleapis.com/language/translate/v2?key={api_key}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "q": [t for _, t in valid_requests],
                "target": dest_lang,
                "source": src_lang,
                "format": "text"
            }
            res = requests.post(url, json=payload, headers=headers, timeout=10)
            if res.status_code == 200:
                data = res.json()
                translations = data.get("data", {}).get("translations", [])
                for (orig_idx, _), trans in zip(valid_requests, translations):
                    results[orig_idx] = trans.get("translatedText", "")
                return results
            else:
                print(f"  Google Translation API error {res.status_code}: {res.text}. Falling back to free API...")
        except Exception as e:
            print(f"  Google Cloud Translation request failed: {e}. Falling back to free API...")
            
    # Fallback to one-by-one translation using free API
    print(f"  Translating {len(valid_requests)} lines one-by-one using free Translate API...")
    for orig_idx, t in valid_requests:
        try:
            encoded_text = urllib.parse.quote(t)
            url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={src_lang}&tl={dest_lang}&dt=t&q={encoded_text}"
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                data = res.json()
                translation = "".join([part[0] for part in data[0] if part[0]])
                results[orig_idx] = translation
            else:
                results[orig_idx] = "Translation failed (API error)."
        except Exception as e:
            print(f"  Translation error: {e}")
            results[orig_idx] = "Translation failed."
            
    return results

def extract_and_rename_pages(cbz_path, output_dir):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    img_extensions = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif')
    extracted_names = []
    
    if os.path.isdir(cbz_path):
        if os.path.abspath(cbz_path) == os.path.abspath(output_dir):
            print(f"Reading pages in-place from directory '{cbz_path}'...")
            file_list = [f for f in os.listdir(cbz_path) if f.lower().endswith(img_extensions)]
            file_list.sort()
            print(f"Found {len(file_list)} pages.")
            return file_list
            
        print(f"Reading pages from directory '{cbz_path}' and copying to '{output_dir}'...")
        file_list = [f for f in os.listdir(cbz_path) if f.lower().endswith(img_extensions)]
        file_list.sort()
        total_pages = len(file_list)
        print(f"Found {total_pages} pages.")
        
        for idx, filename in enumerate(file_list):
            src_path = os.path.join(cbz_path, filename)
            ext = os.path.splitext(filename)[1].lower()
            new_name = f"page_{idx+1:04d}{ext}"
            new_path = os.path.join(output_dir, new_name)
            
            shutil.copy2(src_path, new_path)
            extracted_names.append(new_name)
            
    else:
        print(f"Extracting pages from '{cbz_path}' to '{output_dir}'...")
        with zipfile.ZipFile(cbz_path, 'r') as z:
            # Filter directories and non-images
            file_infos = [info for info in z.infolist() if not info.is_dir()]
            image_infos = [info for info in file_infos if info.filename.lower().endswith(img_extensions)]
            
            # Sort files alphabetically
            image_infos.sort(key=lambda x: x.filename)
            
            total_pages = len(image_infos)
            print(f"Found {total_pages} pages.")
            
            for idx, info in enumerate(image_infos):
                img_data = z.read(info.filename)
                ext = os.path.splitext(info.filename)[1].lower()
                new_name = f"page_{idx+1:04d}{ext}"
                new_path = os.path.join(output_dir, new_name)
                
                with open(new_path, 'wb') as f:
                    f.write(img_data)
                
                extracted_names.append(new_name)
            
    return extracted_names

def parse_ocr_result(result, scale_x, scale_y, pad_x, pad_y, offset_x=0.0, offset_y=0.0, max_w=float('inf'), max_h=float('inf')):
    parsed_lines = []
    if not result or not result[0]:
        return parsed_lines
        
    if isinstance(result[0], dict):
        res_dict = result[0]
        rec_texts = res_dict.get('rec_texts', [])
        rec_scores = res_dict.get('rec_scores', [])
        rec_polys = res_dict.get('rec_polys', res_dict.get('dt_polys', []))
        
        for i in range(len(rec_texts)):
            try:
                text = rec_texts[i]
                confidence = float(rec_scores[i]) if i < len(rec_scores) else 1.0
                
                if i < len(rec_polys):
                    poly = rec_polys[i]
                    box_points = poly.tolist() if hasattr(poly, 'tolist') else list(poly)
                else:
                    box_points = [[0, 0], [0, 0], [0, 0], [0, 0]]
                    
                scaled_box = []
                for pt in box_points:
                    ox = (pt[0] * scale_x) - pad_x + offset_x
                    oy = (pt[1] * scale_y) - pad_y + offset_y
                    ox = max(0.0, min(ox, float(max_w)))
                    oy = max(0.0, min(oy, float(max_h)))
                    scaled_box.append([ox, oy])
                    
                parsed_lines.append({
                    "box": scaled_box,
                    "text": text,
                    "confidence": confidence
                })
            except Exception as e:
                print(f"  Error parsing box at index {i}: {e}")
                
    elif isinstance(result[0], list):
        for line in result[0]:
            if not line:
                continue
            try:
                box_points = line[0]
                text = line[1][0]
                confidence = float(line[1][1])
                
                scaled_box = []
                for pt in box_points:
                    ox = (pt[0] * scale_x) - pad_x + offset_x
                    oy = (pt[1] * scale_y) - pad_y + offset_y
                    ox = max(0.0, min(ox, float(max_w)))
                    oy = max(0.0, min(oy, float(max_h)))
                    scaled_box.append([ox, oy])
                    
                parsed_lines.append({
                    "box": scaled_box,
                    "text": text,
                    "confidence": confidence
                })
            except Exception as e:
                print(f"  Error parsing box line: {e}")
                
    return parsed_lines

def main():
    parser = argparse.ArgumentParser(description="CBZ Comic OCR and Interactive Web Reader Generator")
    parser.add_argument("cbz_path", help="Path to the .cbz archive")
    parser.add_argument("--lang", default="ch", help="Language code (e.g. ch, ja, en)")
    parser.add_argument("--output-dir", "-o", default=None, help="Output directory path (defaults to '<cbz_name>_reader')")
    parser.add_argument("--no-translate", action="store_true", help="Skip Google translation")
    parser.add_argument("--no-open", action="store_true", help="Do not automatically open the web browser when complete")
    
    args = parser.parse_args()
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cbz_abs = os.path.abspath(args.cbz_path)
    
    if not os.path.exists(cbz_abs):
        print(f"Error: CBZ file not found at '{cbz_abs}'")
        sys.exit(1)
        
    # Load Google Vision API key
    google_vision_key = get_google_api_key(script_dir, "GOOGLE_VISION_API_KEY")
    if google_vision_key:
        print("Google Cloud Vision API key found. Enabling high-accuracy cloud OCR.")
    else:
        print("Google Cloud Vision API key not found. Using local PaddleOCR.")
        
    # Load Translation API key with fallback order
    google_translate_key = None
    for name in ["GOOGLE_TRANTE_API_KEY", "GOOGLE_TRANSLATE_API_KEY", "GOOGLE_TRANSLATION_API_KEY", "GOOGLE_VISION_API_KEY"]:
        google_translate_key = get_google_api_key(script_dir, name)
        if google_translate_key:
            break
            
    if google_translate_key:
        print("Google Cloud Translation API key found. Enabling batch translations.")
    else:
        print("Google Cloud Translation API key not found. Using free Translate API (throttling fallback).")
        
    # Check language mapping
    lang_lower = args.lang.lower()
    paddle_lang = PADDLE_LANG_MAP.get(lang_lower, 'ch')
    translate_lang = TRANSLATE_LANG_MAP.get(lang_lower, 'zh-CN')
    
    print(f"OCR Language: {paddle_lang}")
    if not args.no_translate:
        print(f"Translation Source Language: {translate_lang}")
        
    # Load dictionary if Chinese
    is_chinese = paddle_lang == 'ch'
    if is_chinese:
        if not load_cedict(script_dir):
            print("Warning: CC-CEDICT failed to load. Segmentation will be skipped.")
            is_chinese = False
            
    # Set default output directory
    if args.output_dir is None:
        if os.path.isdir(cbz_abs):
            output_dir = cbz_abs
        else:
            cbz_dir = os.path.dirname(cbz_abs)
            cbz_name = os.path.splitext(os.path.basename(cbz_abs))[0]
            output_dir = os.path.join(cbz_dir, f"{cbz_name}_reader")
    else:
        output_dir = os.path.abspath(args.output_dir)
        
    # Extract images
    page_files = extract_and_rename_pages(cbz_abs, output_dir)
    if not page_files:
        print("Error: No image pages found in the archive.")
        sys.exit(1)
        
    # Lazy-initialize PaddleOCR only if fallback is triggered
    ocr = None
    
    ocr_results = []
    total_pages = len(page_files)
    
    for idx, page_file in enumerate(page_files):
        page_path = os.path.join(output_dir, page_file)
        print(f"[{idx+1}/{total_pages}] Processing {page_file}...")
        
        # Load image with OpenCV supporting Unicode paths
        try:
            with open(page_path, 'rb') as f:
                file_bytes = np.frombuffer(f.read(), dtype=np.uint8)
                img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        except Exception as load_err:
            print(f"Warning: Failed to load image {page_file} due to: {load_err}")
            img = None
        if img is None:
            print(f"Warning: Failed to decode image {page_file}. Skipping.")
            continue
            
        h, w = img.shape[:2]
        raw_parsed_lines = []
        google_vision_success = False
        
        if google_vision_key:
            print("  Running Google Cloud Vision OCR (DOCUMENT_TEXT_DETECTION)...")
            vision_results = run_google_vision_ocr_detailed(img, google_vision_key)
            if vision_results is not None:
                raw_parsed_lines = vision_results
                google_vision_success = True
            else:
                print("  Google Cloud Vision OCR failed. Falling back to local PaddleOCR...")
                
        if not google_vision_success:
            if ocr is None:
                print("Initializing PaddleOCR...")
                ocr = PaddleOCR(
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=True,
                    lang=paddle_lang,
                    enable_mkldnn=False,
                    ocr_version='PP-OCRv4'
                )
                
            # 1. Detect speech bubbles
            bubbles = bubble_detector.detect_bubbles(img)
            print(f"  Detected {len(bubbles)} speech bubbles to process individually.")
            
            # 2. Run OCR on each bubble crop
            for b_idx, (bx, by, bw, bh) in enumerate(bubbles):
                crop = img[by:by+bh, bx:bx+bw]
                crop_pad = 20
                # Add a white margin to the bubble crop
                crop_padded = cv2.copyMakeBorder(crop, crop_pad, crop_pad, crop_pad, crop_pad, cv2.BORDER_CONSTANT, value=[255, 255, 255])
                hc_p, wc_p = crop_padded.shape[:2]
                
                # Upscale bubble crop if it's small (PaddleOCR prefers larger characters)
                ocr_crop = crop_padded
                crop_scale = 1.0
                if hc_p < 200 or wc_p < 200:
                    crop_scale = max(2.0, 300.0 / min(hc_p, wc_p))
                    ocr_crop = cv2.resize(crop_padded, None, fx=crop_scale, fy=crop_scale, interpolation=cv2.INTER_LANCZOS4)
                    
                try:
                    crop_result = ocr.ocr(ocr_crop)
                    # Parse using helper: scale_x = scale_y = 1 / crop_scale
                    parsed_crop_lines = parse_ocr_result(
                        crop_result, 
                        scale_x=1.0/crop_scale, 
                        scale_y=1.0/crop_scale, 
                        pad_x=crop_pad, 
                        pad_y=crop_pad, 
                        offset_x=bx, 
                        offset_y=by, 
                        max_w=w, 
                        max_h=h
                    )
                    raw_parsed_lines.extend(parsed_crop_lines)
                except Exception as e:
                    print(f"  Error during OCR of bubble #{b_idx+1}: {e}")
                    
            # 3. Create a bubble-removed page copy to scan for captions, text boxes, and SFX
            remaining_img = img.copy()
            for bx, by, bw, bh in bubbles:
                cv2.rectangle(remaining_img, (bx, by), (bx + bw, by + bh), (255, 255, 255), -1)
                
            # Run OCR on the remaining page
            pad = 50
            padded_img = cv2.copyMakeBorder(remaining_img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=[255, 255, 255])
            h_p, w_p = padded_img.shape[:2]
            
            ocr_img = padded_img
            scale_x = 1.0
            scale_y = 1.0
            if h_p < 800 or w_p < 800:
                scale = max(2.0, 1000.0 / min(h_p, w_p))
                ocr_img = cv2.resize(padded_img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)
                scale_x = w_p / ocr_img.shape[1]
                scale_y = h_p / ocr_img.shape[0]
                
            try:
                page_result = ocr.ocr(ocr_img)
                parsed_page_lines = parse_ocr_result(
                    page_result,
                    scale_x=scale_x,
                    scale_y=scale_y,
                    pad_x=pad,
                    pad_y=pad,
                    offset_x=0.0,
                    offset_y=0.0,
                    max_w=w,
                    max_h=h
                )
                raw_parsed_lines.extend(parsed_page_lines)
            except Exception as e:
                print(f"  Error during OCR of remaining page area: {e}")
            
        # 4. Process all parsed lines: Translate and Segment
        cleaned_texts = [line["text"].replace('\n', ' ').strip() for line in raw_parsed_lines]
        
        # Batch translate
        translations = []
        if not args.no_translate and translate_lang != 'en':
            translations = translate_text_batch(cleaned_texts, translate_lang, 'en', google_translate_key)
        else:
            translations = [""] * len(cleaned_texts)
            
        boxes_data = []
        for line, cleaned_text, translation in zip(raw_parsed_lines, cleaned_texts, translations):
            if not cleaned_text:
                continue
                
            words = []
            if is_chinese:
                words = segment_and_lookup(cleaned_text)
                
            boxes_data.append({
                "box": line["box"],
                "text": line["text"],
                "confidence": line["confidence"],
                "translation": translation,
                "words": words
            })
            
        # 5. Sort boxes by reading order: top-to-bottom
        boxes_data.sort(key=lambda b: sum(pt[1] for pt in b["box"]) / 4)
        print(f"  Total text boxes after merging and sorting: {len(boxes_data)}")
        
        ocr_results.append({
            "page_index": idx + 1,
            "image_file": page_file,
            "width": w,
            "height": h,
            "boxes": boxes_data
        })
        
    # Read HTML Template
    template_path = os.path.join(script_dir, "reader_template.html")
    if not os.path.exists(template_path):
        print(f"Error: Template file not found at '{template_path}'")
        sys.exit(1)
        
    with open(template_path, 'r', encoding='utf-8') as tf:
        template_content = tf.read()
        
    # Inject OCR JSON data
    # Create the complete payload
    comic_title = os.path.splitext(os.path.basename(cbz_abs))[0]
    payload = {
        "title": comic_title,
        "language": args.lang,
        "pages": ocr_results
    }
    
    json_data = json.dumps(payload, ensure_ascii=False, indent=2)
    injected_data_script = f"window.OCR_DATA = {json_data};"
    
    # Replace template placeholder
    final_html = template_content.replace("/* {{OCR_DATA}} */", injected_data_script)
    
    output_html_path = os.path.join(output_dir, "index.html")
    with open(output_html_path, 'w', encoding='utf-8') as hf:
        hf.write(final_html)
        
    print("\n" + "="*50)
    print("Process completed successfully!")
    print(f"Generated Web Reader: {output_html_path}")
    print("="*50 + "\n")
    
    if not args.no_open:
        # Open in browser
        webbrowser.open(f"file:///{urllib.parse.quote(output_html_path)}")

if __name__ == "__main__":
    main()
