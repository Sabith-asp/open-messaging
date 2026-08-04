(function () {
  WA.theme.init();

  const messagesEl = document.getElementById("messages");
  const typingEl = document.getElementById("typingIndicator");

  WA.messageList.init(messagesEl, typingEl);

  async function attemptSend(text, row) {
    WA.bubble.updateStatus(row, "sending");
    try {
      await WA.api.sendMessage(text, WA.store.getSessionId());
      WA.bubble.updateStatus(row, "sent");
    } catch (e) {
      WA.bubble.updateStatus(row, "failed");
    }
  }

  function sendText(text) {
    const msg = { role: "customer", text, ts: Date.now(), status: "sending" };
    const row = WA.messageList.appendBubbleRow(msg, {
      onRetry: () => attemptSend(text, row)
    });
    attemptSend(text, row);
  }

  WA.composer.init({
    textarea: document.getElementById("msgInput"),
    sendBtn: document.getElementById("sendBtn"),
    micBtn: document.getElementById("micBtn"),
    emojiBtn: document.getElementById("emojiBtn"),
    emojiPanel: document.getElementById("emojiPanel"),
    onSend: sendText
  });

  function startNewChat() {
    WA.store.newSession();
    WA.messageList.clear();
    WA.messageList.setTyping(false);
    document.getElementById("msgInput").focus();
  }

  WA.chatHeader.init({
    menuBtn: document.getElementById("menuBtn"),
    menuEl: document.getElementById("waMenu"),
    searchBtn: document.getElementById("searchBtn"),
    headerInfoEl: document.getElementById("headerInfo"),
    menuNewChat: document.getElementById("menuNewChat"),
    menuTheme: document.getElementById("menuTheme"),
    onNewChat: startNewChat
  });

  document.getElementById("backBtn").addEventListener("click", () => {
    window.location.href = "/";
  });

  function renderAgentMessage(m) {
    WA.messageList.setTyping(false);
    WA.messageList.appendBubbleRow({
      role: "agent",
      text: m.text,
      ts: m.ts ? m.ts * 1000 : Date.now(),
      quickReplies: m.quickReplies
    }, {
      onQuickReply: (title) => WA.composer.fillAndSend(title)
    });
  }

  WA.store.init({
    onHistory(msgs) {
      // Replays everything that already happened for this session — both
      // the customer's own past sends and agent replies — so a refresh
      // doesn't drop messages that were already delivered.
      msgs.forEach(m => {
        if (m.role === "agent") {
          renderAgentMessage(m);
        } else {
          WA.messageList.appendBubbleRow({
            role: "customer",
            text: m.text,
            ts: m.ts ? m.ts * 1000 : Date.now(),
            status: "sent"
          });
        }
      });
    },
    onAgentMessage: renderAgentMessage
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  }
})();
