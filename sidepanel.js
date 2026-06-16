// ---- Counting (language-agnostic via Intl.Segmenter) ----

const hasSegmenter = typeof Intl !== "undefined" && "Segmenter" in Intl;
const wordSeg = hasSegmenter
  ? new Intl.Segmenter(undefined, { granularity: "word" })
  : null;
const sentSeg = hasSegmenter
  ? new Intl.Segmenter(undefined, { granularity: "sentence" })
  : null;

function countWords(text) {
  if (!text.trim()) return 0;
  if (wordSeg) {
    let n = 0;
    for (const s of wordSeg.segment(text)) if (s.isWordLike) n++;
    return n;
  }
  // Fallback: split on whitespace (works for space-delimited languages).
  return text.trim().split(/\s+/).length;
}

function countSentences(text) {
  if (!text.trim()) return 0;
  if (sentSeg) {
    let n = 0;
    for (const s of sentSeg.segment(text)) {
      if (s.segment.trim()) n++;
    }
    return n;
  }
  return (text.match(/[^.!?。！？]+[.!?。！？]+/g) || []).length || 1;
}

function countParagraphs(text) {
  const parts = text.split(/\n\s*\n/).filter((p) => p.trim());
  return parts.length;
}

function countLines(text) {
  if (!text) return 0;
  return text.split(/\n/).filter((l) => l.trim()).length;
}

// [...text] iterates by code points, so emoji and non-Latin scripts count as 1.
function charCount(text) {
  return [...text].length;
}

function charCountNoSpace(text) {
  return [...text.replace(/\s/g, "")].length;
}

// Extract lowercased, word-like tokens in any language (order preserved).
function extractWords(text) {
  if (!text.trim()) return [];
  if (wordSeg) {
    const out = [];
    for (const s of wordSeg.segment(text)) {
      if (s.isWordLike) out.push(s.segment.toLowerCase());
    }
    return out;
  }
  return text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
}

// Keyword density for n-word phrases (n-grams). Returns sorted [term, count, pct].
function keywordDensity(text, n = 1, limit = 12) {
  const words = extractWords(text);
  const counts = new Map();
  const total = words.length - n + 1;
  if (total <= 0) return [];
  for (let i = 0; i <= words.length - n; i++) {
    const term = words.slice(i, i + n).join(" ");
    counts.set(term, (counts.get(term) || 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([term, count]) => [term, count, (count / total) * 100]);
}

function formatDuration(seconds) {
  seconds = Math.round(seconds);
  if (seconds < 60) return `${seconds}s`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}m ${s}s`;
}

function computeStats(text) {
  const words = countWords(text);
  return {
    words,
    chars: charCount(text),
    charsNoSpace: charCountNoSpace(text),
    sentences: countSentences(text),
    paragraphs: countParagraphs(text),
    lines: countLines(text),
    readingTime: (words / 230) * 60, // ~230 wpm silent reading
    speakingTime: (words / 130) * 60, // ~130 wpm speaking
  };
}

// ---- DOM wiring ----

const els = {
  input: document.getElementById("input"),
  words: document.getElementById("words"),
  chars: document.getElementById("chars"),
  charsNoSpace: document.getElementById("chars-no-space"),
  sentences: document.getElementById("sentences"),
  paragraphs: document.getElementById("paragraphs"),
  lines: document.getElementById("lines"),
  readingTime: document.getElementById("reading-time"),
  speakingTime: document.getElementById("speaking-time"),
  kdList: document.getElementById("kd-list"),
  savedList: document.getElementById("saved-list"),
  savedCount: document.getElementById("saved-count"),
};

let kdN = 1; // current n-gram size (x1 / x2 / x3)
let savedNotes = []; // sticky saved texts, newest first

function persistSaved() {
  chrome.storage?.local.set({ saved: savedNotes });
}

function renderSaved() {
  els.savedCount.textContent = savedNotes.length
    ? `${savedNotes.length}`
    : "";
  if (!savedNotes.length) {
    els.savedList.innerHTML = `<li class="kd-empty">No saved text yet — type something and hit Save.</li>`;
    return;
  }
  els.savedList.innerHTML = savedNotes
    .map(
      (n) =>
        `<li class="saved-item" data-id="${n.id}">
           <button class="saved-load" data-act="load" title="Load this text">
             <span class="saved-prev"></span> <small>(${n.words} words)</small>
           </button>
           <button class="saved-del" data-act="del" title="Delete">×</button>
         </li>`
    )
    .join("");
  // Preview text via textContent to avoid HTML injection from saved content.
  els.savedList.querySelectorAll(".saved-item").forEach((li, i) => {
    li.querySelector(".saved-prev").textContent =
      savedNotes[i].preview || "(empty)";
  });
}

els.savedList.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  const id = btn.closest(".saved-item")?.dataset.id;
  const note = savedNotes.find((n) => n.id === id);
  if (!note) return;
  if (btn.dataset.act === "load") {
    setText(note.text);
  } else if (btn.dataset.act === "del") {
    savedNotes = savedNotes.filter((n) => n.id !== id);
    persistSaved();
    renderSaved();
  }
});

document.getElementById("saved-toggle").addEventListener("click", () => {
  const collapsed = document
    .getElementById("saved")
    .classList.toggle("collapsed");
  chrome.storage?.local.set({ savedCollapsed: collapsed });
});

document.getElementById("stats-toggle").addEventListener("click", () => {
  const collapsed = document.body.classList.toggle("stats-collapsed");
  chrome.storage?.local.set({ statsCollapsed: collapsed });
});

function renderKeywords() {
  // Skip the (potentially heavy) n-gram pass while the panel is collapsed.
  if (document.getElementById("kd").classList.contains("collapsed")) return;
  const rows = keywordDensity(els.input.value, kdN);
  if (!rows.length) {
    els.kdList.innerHTML = `<li class="kd-empty">No keywords yet.</li>`;
    return;
  }
  els.kdList.innerHTML = rows
    .map(
      ([, count, pct]) =>
        `<li><span class="kd-term"></span><span class="kd-badge">${count} (${pct.toFixed(
          pct < 1 ? 1 : 0
        )}%)</span></li>`
    )
    .join("");
  // Set term text via textContent to avoid HTML injection from page content.
  const items = els.kdList.querySelectorAll(".kd-term");
  rows.forEach(([term], i) => (items[i].textContent = term));
}

function render() {
  const s = computeStats(els.input.value);
  els.words.textContent = s.words.toLocaleString();
  els.chars.textContent = s.chars.toLocaleString();
  els.charsNoSpace.textContent = s.charsNoSpace.toLocaleString();
  els.sentences.textContent = s.sentences.toLocaleString();
  els.paragraphs.textContent = s.paragraphs.toLocaleString();
  els.lines.textContent = s.lines.toLocaleString();
  els.readingTime.textContent = formatDuration(s.readingTime);
  els.speakingTime.textContent = formatDuration(s.speakingTime);
  renderKeywords();
}

function setText(text) {
  els.input.value = text;
  render();
  save();
}

// ---- Persistence ----

function save() {
  chrome.storage?.local.set({ text: els.input.value });
}

function restore() {
  chrome.storage?.local.get(
    ["text", "dark", "kdCollapsed", "savedCollapsed", "statsCollapsed", "saved"],
    (data) => {
      if (data.text) els.input.value = data.text;
      if (data.dark) {
        document.body.classList.add("dark");
        themeBtn.textContent = "☀️";
      }
      savedNotes = Array.isArray(data.saved) ? data.saved : [];
      // Default collapsed; only expand if the user previously opened it.
      document
        .getElementById("kd")
        .classList.toggle("collapsed", data.kdCollapsed !== false);
      document
        .getElementById("saved")
        .classList.toggle("collapsed", data.savedCollapsed !== false);
      document.body.classList.toggle(
        "stats-collapsed",
        data.statsCollapsed === true
      );
      renderSaved();
      render();
    }
  );
}

// ---- Events ----

els.input.addEventListener("input", () => {
  render();
  save();
});

document.getElementById("clear-btn").addEventListener("click", () => {
  setText("");
  els.input.focus();
});

document.getElementById("copy-btn").addEventListener("click", () => {
  navigator.clipboard.writeText(els.input.value).catch(() => {});
});

document.getElementById("paste-btn").addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    setText(text);
  } catch {
    /* clipboard permission denied */
  }
});

document.getElementById("save-btn").addEventListener("click", () => {
  const text = els.input.value.trim();
  if (!text) return;
  const item = {
    id: `${Date.now()}-${savedNotes.length}`,
    text: els.input.value,
    preview: text.replace(/\s+/g, " ").slice(0, 60),
    words: countWords(els.input.value),
  };
  savedNotes.unshift(item);
  if (savedNotes.length > 50) savedNotes.length = 50; // keep storage sane
  persistSaved();
  // Open the Saved panel so the user sees it landed.
  document.getElementById("saved").classList.remove("collapsed");
  chrome.storage?.local.set({ savedCollapsed: false });
  renderSaved();
});

document.getElementById("page-btn").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) return;
  chrome.tabs.sendMessage(tab.id, { type: "GET_PAGE_TEXT" }, (res) => {
    if (chrome.runtime.lastError) return; // e.g. on chrome:// pages
    if (res?.text) setText(res.text);
  });
});

const themeBtn = document.getElementById("theme-toggle");
themeBtn.addEventListener("click", () => {
  const dark = document.body.classList.toggle("dark");
  themeBtn.textContent = dark ? "☀️" : "🌙";
  chrome.storage?.local.set({ dark });
});

// Keyword density: x1 / x2 / x3 tabs.
document.querySelectorAll(".kd-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document
      .querySelectorAll(".kd-tab")
      .forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    kdN = Number(tab.dataset.n);
    renderKeywords();
  });
});

document.getElementById("kd-toggle").addEventListener("click", () => {
  const collapsed = document
    .getElementById("kd")
    .classList.toggle("collapsed");
  chrome.storage?.local.set({ kdCollapsed: collapsed });
  if (!collapsed) renderKeywords(); // compute now that it's visible
});

// Selected text pushed from content script / context menu.
chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === "SELECTION" && msg.text) {
    setText(msg.text);
  }
});

restore();
