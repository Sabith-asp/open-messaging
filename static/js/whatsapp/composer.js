window.WA = window.WA || {};

WA.composer = {
  init({ textarea, sendBtn, micBtn, emojiBtn, emojiPanel, onSend }) {
    this.textarea = textarea;
    this.sendBtn = sendBtn;
    this.micBtn = micBtn;
    this.onSend = onSend;

    this.updateSendMicToggle();

    textarea.addEventListener("input", () => {
      textarea.style.height = "auto";
      textarea.style.height = Math.min(textarea.scrollHeight, 100) + "px";
      this.updateSendMicToggle();
    });

    textarea.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        this.submit();
      }
    });

    sendBtn.addEventListener("click", () => this.submit());

    WA.emojiPicker.init(emojiPanel, (emoji) => {
      const start = textarea.selectionStart ?? textarea.value.length;
      const end = textarea.selectionEnd ?? textarea.value.length;
      textarea.value = textarea.value.slice(0, start) + emoji + textarea.value.slice(end);
      textarea.selectionStart = textarea.selectionEnd = start + emoji.length;
      textarea.focus();
      this.updateSendMicToggle();
    });

    emojiBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      WA.emojiPicker.toggle();
    });
    document.addEventListener("click", (e) => {
      if (!emojiPanel.contains(e.target) && e.target !== emojiBtn) {
        WA.emojiPicker.close();
      }
    });
  },

  /* Mirrors real WhatsApp: mic shows when the composer is empty, the send
     arrow replaces it as soon as there's text to send. */
  updateSendMicToggle() {
    const hasText = this.textarea.value.trim().length > 0;
    this.sendBtn.style.display = hasText ? "flex" : "none";
    this.micBtn.style.display = hasText ? "none" : "flex";
  },

  submit() {
    const text = this.textarea.value.trim();
    if (!text) return;
    this.textarea.value = "";
    this.textarea.style.height = "auto";
    this.updateSendMicToggle();
    this.onSend(text);
  },

  fillAndSend(text) {
    this.textarea.value = text;
    this.submit();
  }
};
