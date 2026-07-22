import uuid
import json
import os
import time
import requests
from flask import Flask, request, jsonify
from datetime import datetime, timezone
from upstash_redis import Redis
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# ===============================
# CONFIGURATION (from env vars)
# ===============================

GENESYS_OM_INBOUND_URL = "https://api.aps1.pure.cloud/api/v2/conversations/messages/inbound/open"
GENESYS_AUTH_URL       = "https://login.aps1.pure.cloud/oauth/token"
INTEGRATION_ID         = os.environ["INTEGRATION_ID"]
GENESYS_CLIENT_ID      = os.environ["GENESYS_CLIENT_ID"]
GENESYS_CLIENT_SECRET  = os.environ["GENESYS_CLIENT_SECRET"]

_redis_url   = os.environ.get("UPSTASH_REDIS_REST_URL", "")
_redis_token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
redis = Redis(url=_redis_url, token=_redis_token) if _redis_url and _redis_token else None

# In-memory fallback for local dev (when Redis not configured)
_mem_store   = {}
_mem_seen    = set()

# ===============================
# AUTO TOKEN MANAGER
# ===============================

_token_cache = {"token": None, "expires_at": 0}

def get_token():
    if _token_cache["token"] and time.time() < _token_cache["expires_at"] - 60:
        return _token_cache["token"]
    r = requests.post(
        GENESYS_AUTH_URL,
        data={"grant_type": "client_credentials"},
        auth=(GENESYS_CLIENT_ID, GENESYS_CLIENT_SECRET)
    )
    r.raise_for_status()
    data = r.json()
    _token_cache["token"] = data["access_token"]
    _token_cache["expires_at"] = time.time() + data.get("expires_in", 86400)
    print("[TOKEN] Fetched new Genesys token")
    return _token_cache["token"]

SESSION_TTL = 86400  # 24 hours

# ===============================
# REDIS HELPERS
# ===============================

def add_message(session_id, msg):
    if redis:
        key = f"session:{session_id}"
        redis.rpush(key, json.dumps(msg))
        redis.expire(key, SESSION_TTL)
    else:
        _mem_store.setdefault(session_id, []).append(msg)

def get_messages(session_id):
    if redis:
        key = f"session:{session_id}"
        raw = redis.lrange(key, 0, -1)
        return [json.loads(m) for m in raw] if raw else []
    return _mem_store.get(session_id, [])

def is_seen(msg_id):
    if redis:
        return redis.sismember("seen_ids", msg_id)
    return msg_id in _mem_seen

def mark_seen(msg_id):
    if redis:
        redis.sadd("seen_ids", msg_id)
        redis.expire("seen_ids", SESSION_TTL)
    else:
        _mem_seen.add(msg_id)


# ===============================
# CHAT UI
# ===============================

@app.route("/", methods=["GET"])
def chat_ui():
    return '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Genesys Open Messaging</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #f0f2f5; display: flex; justify-content: center; align-items: center; height: 100vh; }
  .container { width: 420px; height: 680px; background: #fff; border-radius: 12px; box-shadow: 0 4px 24px rgba(0,0,0,0.12); display: flex; flex-direction: column; overflow: hidden; }
  .header { background: #075e54; color: #fff; padding: 14px 20px; display: flex; align-items: center; gap: 12px; }
  .avatar { width: 38px; height: 38px; background: #25d366; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 15px; flex-shrink: 0; }
  .header-info { flex: 1; }
  .header-info h3 { font-size: 15px; }
  .header-btn { background: rgba(255,255,255,0.15); color: #fff; border: none; border-radius: 16px; padding: 6px 13px; font-size: 12px; cursor: pointer; white-space: nowrap; flex-shrink: 0; }
  .header-btn:hover { background: rgba(255,255,255,0.28); }
  .status-bar { background: #e9f7ef; padding: 6px 16px; font-size: 12px; color: #1a7a4a; border-bottom: 1px solid #d5eeda; }
  .messages { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 8px; background: #efeae2; }
  .msg { max-width: 75%; padding: 8px 12px; border-radius: 8px; font-size: 14px; line-height: 1.4; }
  .msg .time { font-size: 10px; opacity: 0.6; margin-top: 4px; text-align: right; }
  .msg.customer { background: #dcf8c6; align-self: flex-end; border-radius: 8px 0 8px 8px; }
  .msg.agent { background: #fff; align-self: flex-start; border-radius: 0 8px 8px 8px; }
  .msg.system { background: rgba(0,0,0,0.06); align-self: center; font-size: 12px; color: #555; padding: 4px 10px; border-radius: 12px; max-width: 90%; }
  .input-area { padding: 12px 16px; background: #f0f2f5; display: flex; gap: 8px; align-items: center; }
  .input-area input { flex: 1; border: none; border-radius: 24px; padding: 10px 16px; font-size: 14px; background: #fff; outline: none; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
  .input-area button { width: 44px; height: 44px; border-radius: 50%; border: none; background: #075e54; color: #fff; cursor: pointer; font-size: 18px; display: flex; align-items: center; justify-content: center; }
  .input-area button:hover { background: #128c7e; }
  .input-area button:disabled { background: #aaa; cursor: not-allowed; }
  .qr-btn { background: #075e54; color: #fff; border: none; border-radius: 16px; padding: 5px 13px; font-size: 12px; cursor: pointer; margin-top: 2px; }
  .qr-btn:hover { background: #128c7e; }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div class="avatar">C</div>
    <div class="header-info">
      <h3>Customer Simulator</h3>
    </div>
    <button class="header-btn" onclick="newChat()">+ New Chat</button>
  </div>
  <div class="status-bar" id="statusBar">Starting session...</div>
  <div class="messages" id="messages"></div>
  <div class="input-area">
    <input type="text" id="msgInput" placeholder="Type a message..." autofocus />
    <button id="sendBtn" onclick="sendMessage()">&#10148;</button>
  </div>
</div>
<script>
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
    div.innerHTML = html + \'<div class="time">\' + now() + "</div>";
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
              html += \'<div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:4px">\' +
                m.quickReplies.map(q =>
                  `<button class="qr-btn" onclick="sendQuick(\'${q.title.replace(/\'/g,"\\\'")}\')"> ${q.title}</button>`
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
</script>
</body>
</html>'''


# ===============================
# SEND (Customer → Genesys)
# ===============================

@app.route("/send", methods=["POST"])
def send_message():
    data = request.get_json()
    text = data.get("text", "").strip()
    session_id = data.get("session_id", "").strip()

    if not text or not session_id:
        return jsonify({"error": "Missing text or session_id"}), 400

    headers = {
        "Authorization": f"Bearer {get_token()}",
        "Content-Type": "application/json"
    }
    payload = {
        "id": str(uuid.uuid4()),
        "channel": {
            "from": {"id": session_id, "idType": "Opaque"},
            "to": {"id": INTEGRATION_ID},
            "platform": "Open",
            "type": "Private",
            "time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        },
        "type": "Text",
        "text": text,
        "metadata": {}
    }

    r = requests.post(GENESYS_OM_INBOUND_URL, headers=headers, json=payload)
    print(f"[SEND] session={session_id[:8]} text={text!r} → {r.status_code}")

    if r.status_code in (200, 202):
        add_message(session_id, {"role": "customer", "text": text})
        return jsonify({"status": "sent"}), 200
    else:
        return jsonify({"error": r.text, "status": r.status_code}), 400


# ===============================
# POLL (UI fetches messages)
# ===============================

@app.route("/messages", methods=["GET"])
def get_messages_route():
    session_id = request.args.get("session", "")
    if not session_id:
        return jsonify([]), 200
    return jsonify(get_messages(session_id)), 200


# ===============================
# OUTBOUND (Genesys → UI)
# ===============================

@app.route("/genesys/outbound", methods=["POST"])
def genesys_outbound():
    if not request.is_json:
        return jsonify({"status": "ignored"}), 200

    payload = request.get_json(silent=True)
    print("Genesys outbound:", payload)

    if not payload or payload.get("type") not in ("Text", "QuickReply"):
        return jsonify({"status": "ignored"}), 200

    message_text = payload.get("text")
    if not message_text:
        return jsonify({"status": "ignored"}), 200

    # Route reply back to the correct session via to.id
    session_id = payload.get("channel", {}).get("to", {}).get("id", "")

    # Deduplicate — scope fallback key to session to prevent cross-session false dedup
    msg_id = payload.get("id") or payload.get("channel", {}).get("messageId") or f"{session_id}:{message_text[:40]}"
    if not is_seen(msg_id):
        mark_seen(msg_id)
        quick_replies = payload.get("quickReplies") or []
        add_message(session_id, {
            "role": "agent",
            "text": message_text,
            "quickReplies": quick_replies
        })
        print(f"[AGENT] session={session_id[:8] if session_id else '?'} text={message_text!r}")

    return jsonify({"status": "received"}), 200



# ===============================
# APP START
# ===============================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
