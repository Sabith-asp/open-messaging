let SESSION = sessionStorage.getItem("session_id");
if (!SESSION) {
  SESSION = crypto.randomUUID();
  sessionStorage.setItem("session_id", SESSION);
}

function now() { return new Date().toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"}); }

function addMsg(html, type) {
  const box = document.getElementById("messages");
  const div = document.createElement("div");
  div.className = "msg " + type;
  div.innerHTML = html + '<div class="time">' + now() + "</div>";
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

function setStatus(msg, isError) {
  const bar = document.getElementById("statusBar");
  bar.textContent = msg;
  bar.style.color = isError ? "#c0392b" : "#1a7a4a";
  bar.style.background = isError ? "#fdecea" : "#e9f7ef";
}

function newChat() {
  SESSION = crypto.randomUUID();
  sessionStorage.setItem("session_id", SESSION);
  lastCount = 0;
  document.getElementById("messages").innerHTML = "";
  addMsg("Messages sent here appear in Genesys Agent Desktop", "system");
  setStatus("New session started — ready to chat", false);
  document.getElementById("msgInput").focus();
}

async function sendMessage() {
  const input = document.getElementById("msgInput");
  const btn = document.getElementById("sendBtn");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  btn.disabled = true;
  addMsg(text, "customer");
  setStatus("Sending to Genesys...", false);
  try {
    const res = await fetch("/send", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text, session_id: SESSION})
    });
    const data = await res.json();
    if (res.ok) {
      setStatus("Delivered to Genesys ✓", false);
    } else {
      setStatus("Error: " + (data.error || "Failed"), true);
      addMsg("⚠ " + (data.error || "Failed to send"), "system");
    }
  } catch(e) {
    setStatus("Network error", true);
  }
  btn.disabled = false;
  input.focus();
}

function sendQuick(text) {
  document.getElementById("msgInput").value = text;
  sendMessage();
}

document.getElementById("msgInput").addEventListener("keydown", e => {
  if (e.key === "Enter") sendMessage();
});

addMsg("Messages sent here appear in Genesys Agent Desktop", "system");
setStatus("Ready — type a message to start", false);

let lastCount = 0;
setInterval(async () => {
  try {
    const res = await fetch("/messages?session=" + SESSION);
    const msgs = await res.json();
    if (msgs.length > lastCount) {
      msgs.slice(lastCount).forEach(m => {
        if (m.role === "agent") {
          let html = m.text;
          if (m.quickReplies && m.quickReplies.length > 0) {
            html += '<div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:4px">' +
              m.quickReplies.map(q =>
                `<button class="qr-btn" onclick="sendQuick('${q.title.replace(/'/g,"\'")}')"> ${q.title}</button>`
              ).join("") + "</div>";
          }
          addMsg(html, "agent");
          setStatus("Agent replied ✓", false);
        }
      });
      lastCount = msgs.length;
    }
  } catch(e) {}
}, 2000);
