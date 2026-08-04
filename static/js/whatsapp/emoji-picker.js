/* Small self-contained emoji picker — no external asset/CDN dependency. */
window.WA = window.WA || {};

WA.emojiPicker = {
  EMOJIS: [
    "😀","😂","😊","😍","😘","😉","😎","🤔","😴","😢",
    "😡","👍","👎","🙏","👏","🙌","💪","👋","❤️","🔥",
    "🎉","✅","❌","⭐","💯","😅","🥳","😇","🤝","📎"
  ],

  init(panelEl, onPick) {
    this.panelEl = panelEl;
    panelEl.innerHTML = this.EMOJIS.map(e =>
      `<button type="button" data-emoji="${e}">${e}</button>`
    ).join("");
    panelEl.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-emoji]");
      if (btn) onPick(btn.dataset.emoji);
    });
  },

  toggle() {
    this.panelEl.classList.toggle("open");
  },

  close() {
    this.panelEl.classList.remove("open");
  }
};
