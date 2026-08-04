import uuid
import json
import os
import time
import requests
from flask import Flask, request, jsonify, render_template, send_from_directory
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
# Classic UI (default, unchanged behavior) lives at "/". The WhatsApp-style
# UI is a purely alternate presentation layer over the same /send, /messages,
# /genesys/outbound contract below — opt-in via "/whatsapp" or "/?ui=whatsapp".

@app.route("/", methods=["GET"])
def chat_ui():
    if request.args.get("ui") == "whatsapp":
        return render_template("whatsapp.html")
    return render_template("classic.html")


@app.route("/whatsapp", methods=["GET"])
def chat_ui_whatsapp():
    return render_template("whatsapp.html")


@app.route("/manifest.json", methods=["GET"], endpoint="manifest")
def manifest():
    return jsonify({
        "name": "Feebak Support",
        "short_name": "Feebak",
        "start_url": "/whatsapp",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0b141a",
        "theme_color": "#1fb855",
        "icons": [
            {"src": "/static/icons/icon-192.svg", "sizes": "192x192", "type": "image/svg+xml"},
            {"src": "/static/icons/icon-512.svg", "sizes": "512x512", "type": "image/svg+xml"}
        ]
    }), 200, {"Content-Type": "application/manifest+json"}


@app.route("/service-worker.js", methods=["GET"])
def service_worker():
    # Served from the root path (not /static/...) so its default scope covers
    # the whole app without needing a Service-Worker-Allowed header.
    return send_from_directory("static", "service-worker.js", mimetype="application/javascript")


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
        add_message(session_id, {"role": "customer", "text": text, "ts": time.time()})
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
            "quickReplies": quick_replies,
            "ts": time.time()
        })
        print(f"[AGENT] session={session_id[:8] if session_id else '?'} text={message_text!r}")

    return jsonify({"status": "received"}), 200



# ===============================
# APP START
# ===============================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
