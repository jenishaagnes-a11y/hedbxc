// TruthLens Background Service Worker
// Handles API communication and extension state

// ─── State ───────────────────────────────────────────────────────────────────
const tabState = {}; // { [tabId]: { enabled, stats } }

// ─── Real API – Deepfake Detection ───────────────────────────────────────────
// Hits the local FastAPI python backend running on port 8000.
async function callDeepfakeAPI(url, mediaType) {
  try {
    const response = await fetch('http://localhost:8000/detect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, mediaType })
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.statusText}`);
    }

    const data = await response.json();
    
    return {
      verdict: data.verdict,           // 'real' | 'fake' | 'suspicious'
      confidence: data.confidence,     // number 0–100
      reasons: data.reasons || [],     // string[]
      mediaType,                       // 'image' | 'video'
      analyzedAt: new Date().toISOString(),
    };
  } catch (error) {
    console.error("TruthLens Backend Error:", error);
    // Graceful fallback to suspicious if backend fails (e.g., local server offline)
    return {
      verdict: 'suspicious',
      confidence: 0,
      reasons: ['Backend ML service offline or failed: ' + error.message],
      mediaType,
      analyzedAt: new Date().toISOString()
    };
  }
}

// ─── Message Handler ──────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  const tabId = sender.tab?.id;

  switch (message.type) {

    // Content script requests analysis of a media URL
    case 'ANALYZE_MEDIA': {
      callDeepfakeAPI(message.url, message.mediaType)
        .then(result => {
          // Update tab stats
          if (!tabState[tabId]) tabState[tabId] = { enabled: true, stats: { scanned: 0, fake: 0, suspicious: 0 } };
          tabState[tabId].stats.scanned++;
          if (result.verdict === 'fake')       tabState[tabId].stats.fake++;
          if (result.verdict === 'suspicious') tabState[tabId].stats.suspicious++;

          sendResponse({ success: true, result });
        })
        .catch(err => sendResponse({ success: false, error: err.message }));
      return true; // keep channel open for async response
    }

    // Popup requests current tab stats
    case 'GET_STATS': {
      chrome.tabs.query({ active: true, currentWindow: true }, ([tab]) => {
        const id = tab?.id;
        const state = tabState[id] ?? { enabled: true, stats: { scanned: 0, fake: 0, suspicious: 0 } };
        sendResponse({ success: true, state });
      });
      return true;
    }

    // Popup toggles detection on/off
    case 'TOGGLE_DETECTION': {
      if (!tabState[tabId]) tabState[tabId] = { enabled: true, stats: { scanned: 0, fake: 0, suspicious: 0 } };
      tabState[tabId].enabled = message.enabled;
      sendResponse({ success: true });
      return true;
    }

    // Popup requests reset of stats for active tab
    case 'RESET_STATS': {
      chrome.tabs.query({ active: true, currentWindow: true }, ([tab]) => {
        const id = tab?.id;
        if (id) tabState[id] = { enabled: true, stats: { scanned: 0, fake: 0, suspicious: 0 } };
        sendResponse({ success: true });
      });
      return true;
    }

    // Check if detection is enabled for this tab
    case 'IS_ENABLED': {
      const state = tabState[tabId];
      sendResponse({ enabled: state ? state.enabled : true });
      return true;
    }
  }
});

// Clean up state when tab closes
chrome.tabs.onRemoved.addListener(tabId => {
  delete tabState[tabId];
});
