document.getElementById('start-btn').addEventListener('click', async () => {
    try {
        const [tab] = await browser.tabs.query({active: true, currentWindow: true});
        if (!tab) return;

        try {
            await browser.tabs.sendMessage(tab.id, {action: "startSelection"});
            window.close();
        } catch (err) {
            console.log("Injecting content script manually...");
            await browser.scripting.executeScript({
                target: { tabId: tab.id },
                files: ["content.js"]
            });
            await browser.tabs.sendMessage(tab.id, {action: "startSelection"});
            window.close();
        }
    } catch (err) {
        console.error("Popup error:", err);
        alert("Error starting selection: " + err.message + "\nTry refreshing the page.");
    }
});

async function checkStatus() {
    const statusDot = document.getElementById('status-dot');
    const statusText = document.getElementById('status-text');
    
    try {
        await fetch('http://localhost:8000/', { method: 'GET', mode: 'cors' });
        statusDot.style.backgroundColor = '#10b981';
        statusText.innerText = 'Backend Online';
        statusText.style.color = '#10b981';
    } catch (e) {
        statusDot.style.backgroundColor = '#ef4444';
        statusText.innerText = 'Backend Offline';
        statusText.style.color = '#f87171';
    }
}

checkStatus();
