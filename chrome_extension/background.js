// background.js
console.log("Background service worker started.");

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    console.log("Message received in background:", request.action);
    
    if (request.action === "captureAndOcr") {
        console.log("Capturing visible tab...");
        
        // Capture the visible area of the current tab
        chrome.tabs.captureVisibleTab(null, {format: "png"})
            .then(dataUrl => {
                console.log("Tab captured successfully. Sending to backend...");
                
                // Send the base64 image and the crop rectangle to the local Python server
                return fetch('http://localhost:8000/ocr', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ 
                        image: dataUrl,
                        rect: request.rect
                    })
                });
            })
            .then(res => {
                if (!res.ok) {
                    throw new Error(`Server responded with ${res.status}: ${res.statusText}`);
                }
                return res.json();
            })
            .then(data => {
                console.log("OCR response received:", data);
                if (data.error) {
                    sendResponse({error: data.error});
                } else {
                    sendResponse(data);
                }
            })
            .catch(err => {
                console.error("Error in captureAndOcr pipeline:", err);
                sendResponse({error: err.toString()});
            });
        
        // Return true to indicate we will respond asynchronously
        return true; 
    }
});
