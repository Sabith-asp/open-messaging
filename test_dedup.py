"""
Tests for outbound message deduplication in /genesys/outbound.

Forces in-memory mode (redis=None) so tests are self-contained and require
no network access.
"""
import pytest
import endpoint as ep


@pytest.fixture(autouse=True)
def in_memory_mode(monkeypatch):
    """Disable Redis and reset in-memory stores before/after each test."""
    monkeypatch.setattr(ep, "redis", None)
    ep._mem_store.clear()
    ep._mem_seen.clear()
    yield
    ep._mem_store.clear()
    ep._mem_seen.clear()


@pytest.fixture()
def client():
    ep.app.config["TESTING"] = True
    return ep.app.test_client()


def outbound_payload(text, msg_id=None, session_id="session-A"):
    payload = {
        "type": "Text",
        "text": text,
        "channel": {"to": {"id": session_id}},
    }
    if msg_id:
        payload["id"] = msg_id
    return payload


# ── 1. Unique IDs → both messages stored ─────────────────────────────────────

def test_unique_ids_both_stored(client):
    client.post("/genesys/outbound", json=outbound_payload("Hello", msg_id="id-1"))
    client.post("/genesys/outbound", json=outbound_payload("Hello", msg_id="id-2"))

    msgs = ep.get_messages("session-A")
    assert len(msgs) == 2, "Two messages with different IDs must both be stored"


# ── 2. Same unique ID → dedup fires, only one stored ─────────────────────────

def test_same_id_deduped(client):
    client.post("/genesys/outbound", json=outbound_payload("Hello", msg_id="id-dup"))
    client.post("/genesys/outbound", json=outbound_payload("Hello", msg_id="id-dup"))

    msgs = ep.get_messages("session-A")
    assert len(msgs) == 1, "Same message ID must be deduplicated"


# ── 3. No ID, same text, same session → deduped (webhook retry scenario) ─────

def test_no_id_same_text_same_session_deduped(client):
    client.post("/genesys/outbound", json=outbound_payload("Rate us"))
    client.post("/genesys/outbound", json=outbound_payload("Rate us"))

    msgs = ep.get_messages("session-A")
    assert len(msgs) == 1, "Identical text in same session without ID should be deduped (retry guard)"


# ── 4. No ID, same text, DIFFERENT sessions → NOT deduped (the bug fix) ──────

def test_no_id_same_text_different_sessions_not_deduped(client):
    client.post("/genesys/outbound", json=outbound_payload("Rate us", session_id="session-A"))
    client.post("/genesys/outbound", json=outbound_payload("Rate us", session_id="session-B"))

    msgs_a = ep.get_messages("session-A")
    msgs_b = ep.get_messages("session-B")
    assert len(msgs_a) == 1, "session-A should have 1 message"
    assert len(msgs_b) == 1, "session-B should have 1 message — cross-session dedup must not fire"


# ── 5. Non-text / missing text payloads are ignored ──────────────────────────

def test_non_text_type_ignored(client):
    resp = client.post("/genesys/outbound", json={"type": "Event"})
    assert resp.status_code == 200
    assert ep.get_messages("session-A") == []


def test_missing_text_ignored(client):
    resp = client.post("/genesys/outbound", json={"type": "Text", "channel": {"to": {"id": "session-A"}}})
    assert resp.status_code == 200
    assert ep.get_messages("session-A") == []
