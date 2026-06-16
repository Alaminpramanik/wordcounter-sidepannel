// Open the side panel when the toolbar icon is clicked.
chrome.sidePanel
  .setPanelBehavior({ openPanelOnActionClick: true })
  .catch((err) => console.error(err));

// Right-click context menu: "Count selected text".
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "count-selection",
    title: "Count selected text",
    contexts: ["selection"],
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "count-selection" || !tab) return;

  // Open the side panel (must run in the user-gesture path).
  await chrome.sidePanel.open({ tabId: tab.id });

  // Forward the selected text to the panel. A short delay lets the
  // panel finish loading before it receives the message.
  const text = info.selectionText || "";
  setTimeout(() => {
    chrome.runtime
      .sendMessage({ type: "SELECTION", text })
      .catch(() => {});
  }, 300);
});
