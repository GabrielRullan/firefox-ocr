let overlay = null;
let startX, startY;
let selectionBox = null;
let isSelecting = false;

// --- Extension Text-to-Speech (TTS) Engine ---
let ttsPlayingBtn = null;
let extensionUtterance = null;

const speakerSvg = `
<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display: block;">
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
    <path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>
</svg>
`;

const stopSvg = `
<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display: block;">
    <rect x="4" y="4" width="16" height="16" rx="2" ry="2"></rect>
</svg>
`;

function stopExtensionTTS() {
    window.speechSynthesis.cancel();
    if (ttsPlayingBtn) {
        ttsPlayingBtn.innerHTML = speakerSvg;
        ttsPlayingBtn.style.color = '#94a3b8';
        ttsPlayingBtn = null;
    }
    extensionUtterance = null;
}

function toggleExtensionSpeak(text, lang, btn) {
    if (ttsPlayingBtn === btn) {
        stopExtensionTTS();
        return;
    }
    
    stopExtensionTTS();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    
    utterance.onend = () => {
        if (ttsPlayingBtn === btn) {
            stopExtensionTTS();
        }
    };
    utterance.onerror = () => {
        if (ttsPlayingBtn === btn) {
            stopExtensionTTS();
        }
    };

    btn.innerHTML = stopSvg;
    btn.style.color = '#38bdf8';
    ttsPlayingBtn = btn;
    extensionUtterance = utterance;
    window.speechSynthesis.speak(utterance);
}

function detectLanguage(text, words) {
    if (words && words.length > 0 && words.some(w => !w.is_punctuation)) {
        return 'zh-CN';
    }
    // Check for Japanese characters (Hiragana/Katakana)
    if (/[\u3040-\u309f\u30a0-\u30ff]/.test(text)) {
        return 'ja-JP';
    }
    // Check for Chinese characters
    if (/[\u4e00-\u9fa5]/.test(text)) {
        return 'zh-CN';
    }
    return 'en-US';
}

console.log("Manhua OCR content script loaded.");

function initSelection() {
    if (overlay) return; 

    overlay = document.createElement('div');
    overlay.id = 'ocr-selection-overlay';
    overlay.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100vw;
        height: 100vh;
        background-color: rgba(15, 23, 42, 0.3);
        backdrop-filter: blur(1.5px);
        -webkit-backdrop-filter: blur(1.5px);
        z-index: 999999;
        cursor: crosshair;
    `;
    document.body.appendChild(overlay);

    overlay.addEventListener('mousedown', (e) => {
        isSelecting = true;
        startX = e.clientX;
        startY = e.clientY;
        
        selectionBox = document.createElement('div');
        selectionBox.style.cssText = `
            position: fixed;
            border: 2px solid #6366f1;
            border-radius: 4px;
            box-shadow: 0 0 12px rgba(99, 102, 241, 0.4), inset 0 0 8px rgba(99, 102, 241, 0.2);
            background-color: rgba(99, 102, 241, 0.15);
            left: ${startX}px;
            top: ${startY}px;
            pointer-events: none;
            z-index: 1000000;
        `;
        document.body.appendChild(selectionBox);
    });

    overlay.addEventListener('mousemove', (e) => {
        if (!isSelecting) return;
        const currentX = e.clientX;
        const currentY = e.clientY;
        
        selectionBox.style.width = Math.abs(currentX - startX) + 'px';
        selectionBox.style.height = Math.abs(currentY - startY) + 'px';
        selectionBox.style.left = Math.min(startX, currentX) + 'px';
        selectionBox.style.top = Math.min(startY, currentY) + 'px';
    });

    overlay.addEventListener('mouseup', async (e) => {
        if (!isSelecting) return;
        isSelecting = false;
        
        let rect = selectionBox.getBoundingClientRect();
        let isClick = rect.width < 5 && rect.height < 5;
        
        const captureRect = {
            x: isClick ? startX : rect.left,
            y: isClick ? startY : rect.top,
            width: isClick ? 0 : rect.width,
            height: isClick ? 0 : rect.height,
            dpr: window.devicePixelRatio
        };
        
        selectionBox.remove();
        overlay.remove();
        overlay = null;

        if (isClick) {
            rect = {
                left: startX,
                top: startY,
                width: 0,
                height: 0,
                right: startX,
                bottom: startY
            };
        }

        const loading = createStatusIndicator(rect, 'Extracting...');
        
        try {
            console.log("Sending captureAndOcr message to background...");
            const response = await chrome.runtime.sendMessage({
                action: "captureAndOcr",
                rect: captureRect
            });

            loading.remove();
            console.log("Received response from background:", response);

            if (response && response.text) {
                if (response.bubble_rect) {
                    rect = {
                        left: response.bubble_rect.x,
                        top: response.bubble_rect.y,
                        width: response.bubble_rect.width,
                        height: response.bubble_rect.height,
                        right: response.bubble_rect.x + response.bubble_rect.width,
                        bottom: response.bubble_rect.y + response.bubble_rect.height
                    };
                }
                showTranslation(rect, response.text, response.translation, response.words);
            } else if (response && response.error) {
                showError(rect, "OCR Error: " + response.error);
            } else {
                showError(rect, "OCR failed. Check backend.");
            }
        } catch (err) {
            loading.remove();
            console.error("Communication error:", err);
            showError(rect, "Error: " + err.message);
        }
    });
}

function createStatusIndicator(rect, text, isError = false) {
    if (!document.getElementById('ocr-fonts')) {
        const link = document.createElement('link');
        link.id = 'ocr-fonts';
        link.rel = 'stylesheet';
        link.href = 'https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&display=swap';
        document.head.appendChild(link);
    }

    const indicator = document.createElement('div');
    
    let topPos = rect.top - 45;
    if (topPos < 10) topPos = 10;
    
    indicator.style.cssText = `
        position: fixed;
        left: ${rect.left}px;
        top: ${topPos}px;
        background-color: rgba(15, 23, 42, 0.95);
        backdrop-filter: blur(8px);
        -webkit-backdrop-filter: blur(8px);
        border: 1px solid ${isError ? 'rgba(239, 68, 68, 0.4)' : 'rgba(99, 102, 241, 0.4)'};
        color: #ffffff;
        padding: 8px 16px;
        border-radius: 8px;
        z-index: 1000000;
        font-family: 'Outfit', system-ui, -apple-system, sans-serif;
        font-size: 13px;
        font-weight: 500;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3), 0 4px 6px -4px rgba(0, 0, 0, 0.3);
        display: flex;
        align-items: center;
        gap: 8px;
    `;
    
    if (!isError) {
        const pulse = document.createElement('span');
        pulse.style.cssText = `
            width: 8px;
            height: 8px;
            background-color: #6366f1;
            border-radius: 50%;
            display: inline-block;
            animation: ocr-pulse 1.2s infinite ease-in-out;
        `;
        
        if (!document.getElementById('ocr-keyframes')) {
            const style = document.createElement('style');
            style.id = 'ocr-keyframes';
            style.innerHTML = `
                @keyframes ocr-pulse {
                    0%, 100% { transform: scale(0.6); opacity: 0.4; }
                    50% { transform: scale(1.2); opacity: 1; }
                }
            `;
            document.head.appendChild(style);
        }
        indicator.appendChild(pulse);
    } else {
        const errorDot = document.createElement('span');
        errorDot.style.cssText = `
            width: 8px;
            height: 8px;
            background-color: #ef4444;
            border-radius: 50%;
            display: inline-block;
        `;
        indicator.appendChild(errorDot);
    }
    
    const label = document.createElement('span');
    label.innerText = text;
    indicator.appendChild(label);
    
    document.body.appendChild(indicator);
    return indicator;
}

function showError(rect, message) {
    const errorBox = createStatusIndicator(rect, message, true);
    setTimeout(() => errorBox.remove(), 4000);
}

function showTranslation(rect, text, translation, words) {
    if (!document.getElementById('ocr-fonts')) {
        const link = document.createElement('link');
        link.id = 'ocr-fonts';
        link.rel = 'stylesheet';
        link.href = 'https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&display=swap';
        document.head.appendChild(link);
    }

    const boxWidth = 350;
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    
    let left = rect.left;
    let top = rect.top + rect.height + 10;
    
    if (left + boxWidth > viewportWidth) {
        left = viewportWidth - boxWidth - 20;
    }
    if (left < 10) left = 10;
    
    const boxHeight = 240;
    if (top + boxHeight > viewportHeight) {
        top = rect.top - boxHeight - 10;
    }
    if (top < 10) top = 10;

    const resultBox = document.createElement('div');
    resultBox.style.cssText = `
        position: fixed;
        left: ${left}px;
        top: ${top}px;
        width: ${boxWidth}px;
        background-color: rgba(15, 23, 42, 0.95);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        color: #f8fafc;
        border: 1px solid rgba(255, 255, 255, 0.1);
        padding: 18px;
        border-radius: 16px;
        z-index: 1000000;
        font-family: 'Outfit', system-ui, -apple-system, sans-serif;
        box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5), 0 0 40px rgba(0, 0, 0, 0.1);
        display: flex;
        flex-direction: column;
        gap: 14px;
        animation: ocr-card-fade-in 0.25s ease-out;
        box-sizing: border-box;
    `;
    
    if (!document.getElementById('ocr-card-keyframes')) {
        const style = document.createElement('style');
        style.id = 'ocr-card-keyframes';
        style.innerHTML = `
            @keyframes ocr-card-fade-in {
                from { opacity: 0; transform: translateY(10px); }
                to { opacity: 1; transform: translateY(0); }
            }
        `;
        document.head.appendChild(style);
    }
    
    const header = document.createElement('div');
    header.style.cssText = `
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        padding-bottom: 8px;
    `;
    
    const title = document.createElement('span');
    title.innerText = "MANHUA OCR";
    title.style.cssText = `
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.1em;
        background: linear-gradient(135deg, #a5b4fc 0%, #38bdf8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-transform: uppercase;
    `;
    
    const closeBtn = document.createElement('button');
    closeBtn.innerHTML = "&times;";
    closeBtn.style.cssText = `
        background: rgba(255, 255, 255, 0.06);
        border: none;
        width: 22px;
        height: 22px;
        border-radius: 50%;
        color: #94a3b8;
        font-size: 16px;
        line-height: 1;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: all 0.2s ease;
        padding: 0;
    `;
    closeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        stopExtensionTTS();
        resultBox.remove();
    });
    closeBtn.addEventListener('mouseenter', () => {
        closeBtn.style.backgroundColor = 'rgba(239, 68, 68, 0.2)';
        closeBtn.style.color = '#ef4444';
    });
    closeBtn.addEventListener('mouseleave', () => {
        closeBtn.style.backgroundColor = 'rgba(255, 255, 255, 0.06)';
        closeBtn.style.color = '#94a3b8';
    });
    
    header.appendChild(title);
    header.appendChild(closeBtn);
    resultBox.appendChild(header);

    const transContainer = document.createElement('div');
    transContainer.style.cssText = `
        display: flex;
        flex-direction: column;
        gap: 6px;
    `;

    const transHeader = document.createElement('div');
    transHeader.style.cssText = `
        display: flex;
        justify-content: space-between;
        align-items: center;
    `;

    const transLabel = document.createElement('span');
    transLabel.innerText = "ENGLISH TRANSLATION";
    transLabel.style.cssText = `
        font-size: 9px;
        font-weight: 700;
        color: #94a3b8;
        letter-spacing: 0.05em;
    `;

    const ttsTransBtn = document.createElement('button');
    ttsTransBtn.innerHTML = speakerSvg;
    ttsTransBtn.style.cssText = `
        background: transparent;
        border: none;
        color: #94a3b8;
        cursor: pointer;
        padding: 0 4px;
        display: flex;
        align-items: center;
        transition: color 0.2s;
    `;
    ttsTransBtn.title = "Speak Translation";
    ttsTransBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleExtensionSpeak(translation || "", 'en-US', ttsTransBtn);
    });

    const transDiv = document.createElement('div');
    transDiv.style.cssText = `
        font-size: 15px;
        line-height: 1.5;
        font-weight: 500;
        color: #f8fafc;
        word-break: break-word;
    `;
    transDiv.innerText = translation || "Translation pending...";

    transHeader.appendChild(transLabel);
    transHeader.appendChild(ttsTransBtn);
    transContainer.appendChild(transHeader);
    transContainer.appendChild(transDiv);
    resultBox.appendChild(transContainer);

    const originalContainer = document.createElement('div');
    originalContainer.style.cssText = `
        background-color: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.06);
        padding: 10px 14px;
        border-radius: 10px;
        display: flex;
        flex-direction: column;
        gap: 6px;
    `;
    
    const origHeader = document.createElement('div');
    origHeader.style.cssText = `
        display: flex;
        justify-content: space-between;
        align-items: center;
    `;

    const origLabel = document.createElement('span');
    origLabel.innerText = "CHINESE (HOVER FOR DICTIONARY)";
    origLabel.style.cssText = `
        font-size: 9px;
        font-weight: 700;
        color: #94a3b8;
        letter-spacing: 0.05em;
    `;

    const ttsOrigBtn = document.createElement('button');
    ttsOrigBtn.innerHTML = speakerSvg;
    ttsOrigBtn.style.cssText = `
        background: transparent;
        border: none;
        color: #94a3b8;
        cursor: pointer;
        padding: 0 4px;
        display: flex;
        align-items: center;
        transition: color 0.2s;
    `;
    ttsOrigBtn.title = "Speak Original Text";
    ttsOrigBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        const detectedLang = detectLanguage(text, words);
        toggleExtensionSpeak(text, detectedLang, ttsOrigBtn);
    });

    origHeader.appendChild(origLabel);
    origHeader.appendChild(ttsOrigBtn);
    originalContainer.appendChild(origHeader);
    
    const origText = document.createElement('span');
    origText.style.cssText = `
        font-family: 'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif;
        font-size: 16px;
        display: flex;
        flex-wrap: wrap;
        gap: 2px;
        line-height: 1.6;
        user-select: text;
        color: #e2e8f0;
    `;
    
    if (words && words.length > 0) {
        words.forEach(w => {
            if (w.is_punctuation) {
                const punctSpan = document.createElement('span');
                punctSpan.innerText = w.word;
                origText.appendChild(punctSpan);
            } else {
                const wordSpan = document.createElement('span');
                wordSpan.innerText = w.word;
                wordSpan.style.cssText = `
                    border-bottom: 2px dotted #818cf8;
                    cursor: help;
                    position: relative;
                    padding: 0 1px;
                    border-radius: 2px;
                    transition: all 0.15s ease;
                `;
                
                let tooltip = null;
                
                wordSpan.addEventListener('mouseenter', () => {
                    wordSpan.style.backgroundColor = 'rgba(129, 140, 248, 0.15)';
                    wordSpan.style.color = '#a5b4fc';
                    
                    tooltip = document.createElement('div');
                    tooltip.style.cssText = `
                        position: absolute;
                        bottom: 130%;
                        left: 50%;
                        transform: translateX(-50%);
                        background: rgba(30, 41, 59, 0.98);
                        border: 1px solid rgba(255, 255, 255, 0.15);
                        backdrop-filter: blur(8px);
                        -webkit-backdrop-filter: blur(8px);
                        color: #f8fafc;
                        padding: 10px 14px;
                        border-radius: 10px;
                        font-size: 12px;
                        font-family: 'Outfit', system-ui, sans-serif;
                        z-index: 1000001;
                        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.5), 0 8px 10px -6px rgba(0, 0, 0, 0.5);
                        pointer-events: none;
                        min-width: 160px;
                        max-width: 250px;
                        display: flex;
                        flex-direction: column;
                        gap: 6px;
                        animation: ocr-tooltip-fade-in 0.15s ease-out;
                        box-sizing: border-box;
                    `;
                    
                    if (!document.getElementById('ocr-tooltip-keyframes')) {
                        const tStyle = document.createElement('style');
                        tStyle.id = 'ocr-tooltip-keyframes';
                        tStyle.innerHTML = `
                            @keyframes ocr-tooltip-fade-in {
                                from { opacity: 0; transform: translate(-50%, 6px); }
                                to { opacity: 1; transform: translate(-50%, 0); }
                            }
                        `;
                        document.head.appendChild(tStyle);
                    }
                    
                    const tHeader = document.createElement('div');
                    tHeader.style.cssText = `
                        display: flex;
                        justify-content: space-between;
                        align-items: baseline;
                        border-bottom: 1px solid rgba(255, 255, 255, 0.1);
                        padding-bottom: 4px;
                        gap: 8px;
                    `;
                    
                    const tWord = document.createElement('span');
                    tWord.innerText = w.word;
                    tWord.style.cssText = `
                        font-size: 14px;
                        font-weight: 700;
                        color: #ffffff;
                    `;
                    
                    const tPinyin = document.createElement('span');
                    tPinyin.innerText = `[${w.pinyin}]`;
                    tPinyin.style.cssText = `
                        font-style: italic;
                        color: #38bdf8;
                        font-weight: 500;
                        font-size: 11px;
                    `;
                    
                    tHeader.appendChild(tWord);
                    tHeader.appendChild(tPinyin);
                    tooltip.appendChild(tHeader);
                    
                    const tDefList = document.createElement('ol');
                    tDefList.style.cssText = `
                        margin: 0;
                        padding-left: 14px;
                        color: #cbd5e1;
                        font-size: 11px;
                        line-height: 1.4;
                    `;
                    
                    const defsToShow = w.definitions.slice(0, 4);
                    defsToShow.forEach(d => {
                        const li = document.createElement('li');
                        li.innerText = d;
                        li.style.marginBottom = '2px';
                        tDefList.appendChild(li);
                    });
                    
                    tooltip.appendChild(tDefList);
                    
                    const arrow = document.createElement('div');
                    arrow.style.cssText = `
                        position: absolute;
                        top: 100%;
                        left: 50%;
                        transform: translateX(-50%);
                        border-width: 6px;
                        border-style: solid;
                        border-color: rgba(30, 41, 59, 0.98) transparent transparent transparent;
                    `;
                    tooltip.appendChild(arrow);
                    
                    wordSpan.appendChild(tooltip);
                });
                
                wordSpan.addEventListener('mouseleave', () => {
                    wordSpan.style.backgroundColor = 'transparent';
                    wordSpan.style.color = 'inherit';
                    if (tooltip) {
                        tooltip.remove();
                        tooltip = null;
                    }
                });
                
                origText.appendChild(wordSpan);
            }
        });
    } else {
        origText.innerText = text;
    }
    
    originalContainer.appendChild(origLabel);
    originalContainer.appendChild(origText);
    resultBox.appendChild(originalContainer);
    
    document.body.appendChild(resultBox);
}

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    console.log("Message received in content script:", request.action);
    if (request.action === "startSelection") {
        initSelection();
        sendResponse({status: "started"});
    }
});
