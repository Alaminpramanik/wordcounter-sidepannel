// Runs on every page. Streams the current text selection to the side panel
// and answers requests for the full page text.

let lastSent = "";

function sendSelection() {
  const text = (window.getSelection()?.toString() || "").trim();
  if (text === lastSent) return;
  lastSent = text;
  if (!text) return; // don't clobber the panel when the user just deselects
  chrome.runtime.sendMessage({ type: "SELECTION", text }).catch(() => {});
}

document.addEventListener("mouseup", sendSelection);
document.addEventListener("keyup", (e) => {
  // Selection via keyboard (shift+arrows, ctrl+a).
  if (e.shiftKey || e.key === "a") sendSelection();
});

// The panel can ask for the whole page's text.
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "GET_PAGE_TEXT") {
    sendResponse({ text: document.body?.innerText || "" });
  }
  return true;
});
