# Manhua OCR Translator

A browser extension and local backend server designed to perform OCR (Optical Character Recognition) on web-based manga and manhua. This tool allows users to select a region of the screen and receive the Chinese text detected within that region.

## Features

- **Region Selection**: Easy-to-use crosshair tool for selecting text blocks.
- **Lightweight PaddleOCR Engine**: High-performance Chinese OCR optimized with `PP-OCRv4` mobile models, cutting CPU inference down to ~1 second.
- **Advanced Preprocessing**: Auto-converts to grayscale, normalizes contrast, upscales low-res regions using Lanczos, and cleans up manga screentones with Otsu binarization.
- **Sentence Translation**: Automatic translation to English using Google Translate API.
- **CC-CEDICT Dictionary Integration**: Local dictionary parsing and Maximum Forward Matching (MaxMatch) segmentation to break down sentences into vocabulary words.
- **Premium Card UI**: Renders translation overlay in a modern float card with HSL colors and interactive dashed-underlined Chinese words that show Pinyin and definitions on hover.
- **Multi-Browser**: Parity support for Firefox and Chrome (Manifest V3).

## Project Structure

- `/backend`: Python FastAPI server using PaddleOCR, translation helpers, and CC-CEDICT.
- `/firefox_extension`: Extension code for Firefox (Manifest V3).
- `/chrome_extension`: Extension code for Chrome (Manifest V3).

## Setup Instructions

### 1. Backend Setup

1. Navigate to the `backend` directory.
2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the server:
   ```bash
   python main.py
   ```
   On first start, the server automatically downloads and parses the CC-CEDICT database.
   The server will start on `http://localhost:8000`.

### 2. Extension Installation

#### Firefox
1. Open Firefox and navigate to `about:debugging#/runtime/this-firefox`.
2. Click **Load Temporary Add-on**.
3. Select the `manifest.json` file inside the `firefox_extension` folder.

#### Chrome
1. Open Chrome and navigate to `chrome://extensions/`.
2. Enable **Developer mode** in the top right.
3. Click **Load unpacked**.
4. Select the `chrome_extension` folder.

## Usage

1. Ensure the backend server is running on `localhost:8000` (if using the browser extension).
2. Open any manhua page in your browser.
3. Click the extension icon and select **Select Text**.
4. Click and drag to draw a box around a Chinese speech bubble.
5. A beautiful translation card will appear. Hover over individual Chinese words to see their Pinyin and definitions!

## CBZ OCR Script & Web Reader

You can also run OCR on a complete local `.cbz` (Comic Book Zip) file to generate a self-contained, interactive web reader, or batch-process folders containing multiple chapters.

### Single Chapter Execution

1. Navigate to the `backend` directory.
2. Run the script using the virtual environment:
   ```bash
   python cbz_ocr.py path/to/comic.cbz [options]
   ```
   **Options:**
   - `--lang <lang_code>`: OCR language, e.g. `ch` (Chinese, default), `ja` (Japanese), `en` (English).
   - `--output-dir <path>` or `-o <path>`: Custom output folder. By default, it creates a folder named `<cbz_filename>_reader/` in the same directory as the `.cbz`.
   - `--no-translate`: Skip translation to English.
   - `--no-open`: Disable automatically opening the browser when done.

### Batch Processing Multi-Chapter Comics

To run OCR, translation, CEDICT dictionary lookup, and index reader generation in batch across all chapters:
1. Ensure each chapter subdirectory under the manga directory contains the chapter's `.cbz` or `.zip` file (e.g. `仙王的日常生活/第001-1话/001-1 妖王降临！_937a81.cbz`).
2. Run the batch script:
   ```bash
   python backend/batch_ocr_runner.py --manga "仙王的日常生活" [options]
   ```
   **Options:**
   - `--manga <manga_name>`: The subdirectory name of the manga (e.g. `驭灵师`, `仙王的日常生活`).
   - `--single <chapter_name>`: Run OCR on only a single specific chapter directory (e.g. `--single 第001-2话`).
   
   The batch script will skip any chapters that already have a generated `index.html` file, making it easy to pause and resume.

### Interactive Web Reader

The script extracts the images, performs OCR and translation, and generates an `index.html` file in the output folder. 
Double-click `index.html` to open it in any web browser. No local web server is required (bypasses CORS restrictions).

**Features:**
- **Page & Scroll Modes**: Toggle between page-by-page rendering (Horizontal) and continuous scrolling (Vertical/Webtoon).
- **Responsive Overlays**: Text bounding boxes scale automatically when resizing the window. Hover to highlight and click to open translation.
- **Pinyin & Word Meanings**: For Chinese comics, hovering over text characters displays their dictionary definitions.
- **Full-Text Search**: Search for words in both original and translated text. Clicking a search match jumps directly to that page and pulses the matching box.
- **Keyboard Shortcuts**: Use `←`/`→` for paging, `B` to toggle bounding boxes, `S` to open the search bar, and `M` to toggle layout modes.

## Roadmap

- [x] Integrate CC-CEDICT for word-by-word translation.
- [x] Implement an overlay system to show translation directly over the original text.
- [x] Implement CBZ batch OCR and interactive standalone reader.
- [x] Auto-detection of text bubbles.

## License

MIT

