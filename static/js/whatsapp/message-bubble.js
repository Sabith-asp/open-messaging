/* Builds message bubble DOM nodes. Text is inserted via textContent only —
   never innerHTML — so message content (customer input or agent/Genesys
   payload text) can never be interpreted as markup. */
window.WA = window.WA || {};

function waFormatTime(tsMs) {
  return new Date(tsMs).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

const WA_TICK_SENT = '<svg viewBox="0 0 16 11"><path d="M11.1.6c-.2-.2-.5-.2-.7 0L4.7 6.3 2.1 3.7c-.2-.2-.5-.2-.7 0-.2.2-.2.5 0 .7l2.9 3c.1.1.2.1.4.1s.3 0 .4-.1L11.1 1.3c.2-.2.2-.5 0-.7z"/></svg>';
const WA_TICK_DOUBLE = '<svg viewBox="0 0 16 11"><path d="M15.1.6c-.2-.2-.5-.2-.7 0L8.7 6.3 6.1 3.7c-.2-.2-.5-.2-.7 0-.2.2-.2.5 0 .7l2.9 3c.1.1.2.1.4.1s.3 0 .4-.1L15.1 1.3c.2-.2.2-.5 0-.7zM.6 3.7c-.2.2-.2.5 0 .7l2.9 3c.1.1.2.1.4.1s.3 0 .4-.1l.6-.6-3-3.1c-.2-.2-.5-.2-.7 0z"/></svg>';

WA.bubble = {
  /**
   * @param {{role:'customer'|'agent', text:string, ts:number, status?:'sending'|'sent'|'failed', quickReplies?:Array}} msg
   * @param {{onRetry?: Function, onQuickReply?: Function}} handlers
   */
  create(msg, handlers = {}) {
    const isOut = msg.role === "customer";
    const row = document.createElement("div");
    row.className = "wa-row " + (isOut ? "out" : "in");

    const bubble = document.createElement("div");
    bubble.className = "wa-bubble" + (msg.status === "failed" ? " failed" : "");

    const textEl = document.createElement("div");
    textEl.className = "wa-bubble__text";
    textEl.textContent = msg.text;
    bubble.appendChild(textEl);

    const meta = document.createElement("div");
    meta.className = "wa-bubble__meta";
    const timeSpan = document.createElement("span");
    timeSpan.textContent = waFormatTime(msg.ts);
    meta.appendChild(timeSpan);

    if (isOut && msg.status !== "failed") {
      const tick = document.createElement("span");
      tick.className = "wa-tick";
      tick.innerHTML = msg.status === "sending" ? "" : msg.status === "sent" ? WA_TICK_DOUBLE : WA_TICK_SENT;
      meta.appendChild(tick);
    }
    bubble.appendChild(meta);

    if (isOut) {
      const failedRow = document.createElement("div");
      failedRow.className = "wa-bubble__failed-row";
      failedRow.style.display = msg.status === "failed" ? "flex" : "none";
      const label = document.createElement("span");
      label.textContent = "⚠ Failed to send";
      failedRow.appendChild(label);
      const retryBtn = document.createElement("button");
      retryBtn.className = "wa-retry-btn";
      retryBtn.type = "button";
      retryBtn.textContent = "Retry";
      retryBtn.addEventListener("click", () => handlers.onRetry && handlers.onRetry(msg, row));
      failedRow.appendChild(retryBtn);
      bubble.appendChild(failedRow);
    }

    if (!isOut && msg.quickReplies && msg.quickReplies.length) {
      const qrWrap = document.createElement("div");
      qrWrap.className = "wa-quick-replies";
      msg.quickReplies.forEach(q => {
        const btn = document.createElement("button");
        btn.className = "wa-qr-btn";
        btn.type = "button";
        btn.textContent = q.title;
        btn.addEventListener("click", () => handlers.onQuickReply && handlers.onQuickReply(q.title));
        qrWrap.appendChild(btn);
      });
      bubble.appendChild(qrWrap);
    }

    row.appendChild(bubble);
    return row;
  },

  updateStatus(row, status) {
    const bubble = row.querySelector(".wa-bubble");
    bubble.classList.toggle("failed", status === "failed");
    const tick = row.querySelector(".wa-tick");
    if (tick) {
      tick.style.display = status === "failed" ? "none" : "inline-block";
      tick.innerHTML = status === "sent" ? WA_TICK_DOUBLE : status === "sending" ? "" : WA_TICK_SENT;
    }
    const failedRow = row.querySelector(".wa-bubble__failed-row");
    if (failedRow) failedRow.style.display = status === "failed" ? "flex" : "none";
  }
};
