window.WA = window.WA || {};

function waDateKey(tsMs) {
  const d = new Date(tsMs);
  return d.toDateString();
}

function waDateLabel(tsMs) {
  const d = new Date(tsMs);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (waDateKey(tsMs) === waDateKey(today.getTime())) return "Today";
  if (waDateKey(tsMs) === waDateKey(yesterday.getTime())) return "Yesterday";
  return d.toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
}

WA.messageList = {
  init(container, typingEl) {
    this.container = container;
    this.typingEl = typingEl;
    this.lastDateKey = null;
  },

  scrollToBottom() {
    this.container.scrollTop = this.container.scrollHeight;
  },

  maybeInsertDateSeparator(tsMs) {
    const key = waDateKey(tsMs);
    if (key === this.lastDateKey) return;
    this.lastDateKey = key;
    const sep = document.createElement("div");
    sep.className = "wa-date-separator";
    sep.textContent = waDateLabel(tsMs);
    this.container.insertBefore(sep, this.typingEl);
  },

  appendBubbleRow(msg, handlers) {
    this.maybeInsertDateSeparator(msg.ts);
    const row = WA.bubble.create(msg, handlers);
    this.container.insertBefore(row, this.typingEl);
    this.scrollToBottom();
    return row;
  },

  appendSystem(text) {
    const el = document.createElement("div");
    el.className = "wa-system-msg";
    el.textContent = text;
    this.container.insertBefore(el, this.typingEl);
    this.scrollToBottom();
  },

  setTyping(visible) {
    this.typingEl.classList.toggle("visible", visible);
    if (visible) this.scrollToBottom();
  },

  clear() {
    Array.from(this.container.children).forEach(child => {
      if (child !== this.typingEl) child.remove();
    });
    this.lastDateKey = null;
  },

  /** Simple client-side search: highlights + scrolls to first match. No backend involved. */
  search(query) {
    const rows = this.container.querySelectorAll(".wa-bubble__text");
    rows.forEach(el => { el.style.outline = ""; });
    if (!query) return;
    const q = query.toLowerCase();
    for (const el of rows) {
      if (el.textContent.toLowerCase().includes(q)) {
        el.style.outline = "2px solid var(--wa-accent)";
        el.closest(".wa-row").scrollIntoView({ block: "center", behavior: "smooth" });
        break;
      }
    }
  }
};
