# Word Counter — Chrome Side Panel

A Manifest V3 Chrome extension that counts words, characters, sentences,
paragraphs and lines for text in **any language** (English, বাংলা, 中文, 日本語,
العربية, …) using the browser's `Intl.Segmenter`.

## Features

**Core counting (live):**
- Words, characters (with & without spaces), sentences, paragraphs, lines
- Estimated reading time (~230 wpm) and speaking time (~130 wpm)
- Works for all languages, including ones without spaces (CJK, Thai)

**Selection-based:**
- Select text on any web page → it appears in the panel automatically
- Right-click → **Count selected text**
- **Count this page** button grabs the full page text

**Quality of life:** paste / copy / clear, dark mode, text is auto-saved.

## Load it in Chrome

1. Open `chrome://extensions`
2. Turn on **Developer mode** (top right)
3. Click **Load unpacked** and select this folder
4. Click the extension icon (or pin it) to open the side panel

## Files

| File | Purpose |
|------|---------|
| `manifest.json` | Extension config (MV3) |
| `background.js` | Service worker — opens panel, context menu |
| `content.js` | Reads page selection / page text |
| `sidepanel.html/.css/.js` | The panel UI and counting logic |
| `icons/` | Toolbar icons |
