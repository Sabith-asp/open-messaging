/* Thin wrapper over the existing, unchanged backend contract:
   POST /send  { text, session_id } -> { status } | { error }
   GET  /messages?session=ID -> [ { role, text, ts, quickReplies? }, ... ] */
window.WA = window.WA || {};

WA.api = {
  async sendMessage(text, sessionId) {
    const res = await fetch("/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, session_id: sessionId })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Failed to send");
    return data;
  },

  async fetchMessages(sessionId) {
    const res = await fetch("/messages?session=" + encodeURIComponent(sessionId));
    if (!res.ok) throw new Error("Failed to fetch messages");
    return res.json();
  }
};
