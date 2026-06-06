# Agent Notes - Manhua OCR Project

This document serves as a technical handoff and knowledge base for AI agents working on this project.

## Technical Architecture

### Communication Flow
1. **User Action**: Clicks "Select Text" in `popup.html`.
2. **Popup**: Sends a message to `content.js` to initialize the selection tool.
3. **Content Script**: Draws a canvas overlay. When the user finishes dragging, it captures the viewport using `chrome.tabs.captureVisibleTab` (via `background.js`) or similar.
4. **Content Script**: Sends the Base64 image and the selection coordinates (x, y, width, height) + `devicePixelRatio` to the `backend`.
5. **Backend**: 
   - Decodes Base64.
   - Crops the image based on DPR-adjusted coordinates.
   - Preprocesses (Grayscale, Resize, Padding).
   - Runs `PaddleOCR`.
   - Returns the detected text.

### Key Considerations
- **DPR (Device Pixel Ratio)**: Essential for high-resolution screens. Coordinates from the browser must be multiplied by `window.devicePixelRatio` before cropping the screenshot on the backend.
- **Vertical Text**: PaddleOCR is initialized with `use_textline_orientation=True` to handle vertical Chinese characters.
- **CORS**: The FastAPI server allows all origins to accommodate browser extension requests.

## Known Issues & Gotchas
- **Port Conflicts**: The backend defaults to port 8000. If another service is running there, it will fail to bind.
- **Image Padding**: PaddleOCR performs better when there is a small white border around the text. The backend adds a 20px white border during preprocessing.
- **Browser Differences**: 
  - Chrome uses Manifest V3 (`background.js` is a service worker).
  - Firefox currently uses Manifest V2 (or V3 with different API implementations).
  - `captureVisibleTab` requires specific permissions and must be called from the background script.
- **Vertical Scroll Flex Centering**: In Scroll Mode (`mode-vertical`), `.workspace.mode-vertical` must use `justify-content: flex-start` to override the base class's `justify-content: center`. Centering a vertical stack that is taller than the viewport causes the browser to push pages at the top (e.g. page 1 to 28) into the negative scroll coordinate space, making them inaccessible.

## Roadmap & Tasks
- [x] **Translation Layer**: Integrated Google Translate's free API directly into the FastAPI backend (sentence-level translation).
- [x] **Speed Improvements**: Upgraded OCR engine from server to the mobile `PP-OCRv4` lightweight model.
- [x] **UI Card Overlay**: Created beautiful, responsive HSL styled float cards inside `content.js` to render the English translation alongside collapsible Chinese text.
- [x] **CC-CEDICT Dictionary Lookup**: Integrated high-speed local parsing of CC-CEDICT (197k+ entries), Maximum Forward Matching (MaxMatch) word segmentation on the backend, and interactive hover tooltip UI cards on the frontend showing pinyin and translations.
- [x] **Auto-Bubble Detection**: Research using a custom OpenCV bubble contour detection pipeline to automate screenshot capture.
- [x] **Manga-Specific Folder Organization**: Created a utility script `organize_chapters.py` to organize all 182 chapters of the new comic `仙王的日常生活` into folders of the pattern `第<prefix>话/`.
- [x] **Generalized Batch Runner**: Updated `batch_ocr_runner.py` to support CLI argument `--manga` (default: `驭灵师`) and support extracting and running OCR directly from local `.cbz`/`.zip` files located within the chapter directories.
- [x] **Batch OCR Progress for New Comic**: Successfully completed OCR, translation, word segmentation, and standalone reader `index.html` generation for **56 chapters** of `仙王的日常生活` (up to `第055话`).

## Development Commands
- **Backend**: `python main.py`
- **Tests**: `python test_ocr_real.py`, `python test_analyze_crop.py`, or `python test_translate.py`
