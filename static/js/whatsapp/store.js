/* Polling loop over the existing, unchanged /messages endpoint. Adaptive
   interval is a client-only optimization (faster while the tab is visible,
   slower when backgrounded) — it does not change the backend contract. */
window.WA = window.WA || {};

WA.store = {
  SESSION_KEY: "wa_session_id",
  lastCount: 0,
  pollTimer: null,

  getSessionId() {
    let id = sessionStorage.getItem(this.SESSION_KEY);
    if (!id) {
      id = crypto.randomUUID();
      sessionStorage.setItem(this.SESSION_KEY, id);
    }
    return id;
  },

  newSession() {
    const id = crypto.randomUUID();
    sessionStorage.setItem(this.SESSION_KEY, id);
    this.lastCount = 0;
    this._historyLoaded = false;
    return id;
  },

  init({ onHistory, onAgentMessage }) {
    this.onHistory = onHistory;
    this.onAgentMessage = onAgentMessage;
    this._historyLoaded = false;
    this._visibilityHandler = () => this.schedulePoll(0);
    document.addEventListener("visibilitychange", this._visibilityHandler);
    this.schedulePoll(0);
  },

  currentInterval() {
    return document.hidden ? 4000 : 1500;
  },

  schedulePoll(delay) {
    clearTimeout(this.pollTimer);
    this.pollTimer = setTimeout(() => this.poll(), delay ?? this.currentInterval());
  },

  async poll() {
    try {
      const msgs = await WA.api.fetchMessages(this.getSessionId());
      if (!this._historyLoaded) {
        // First load for this session — render everything that already
        // happened (both the customer's own past sends and agent replies),
        // not just agent messages, so a refresh doesn't drop the thread.
        this._historyLoaded = true;
        this.lastCount = msgs.length;
        if (msgs.length) this.onHistory(msgs);
      } else if (msgs.length > this.lastCount) {
        msgs.slice(this.lastCount).forEach(m => {
          if (m.role === "agent") this.onAgentMessage(m);
        });
        this.lastCount = msgs.length;
      }
    } catch (e) {
      /* transient network error — next scheduled poll retries */
    }
    this.schedulePoll();
  }
};
