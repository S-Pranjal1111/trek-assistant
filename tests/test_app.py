import hashlib
import hmac
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import brain, whatsapp
from app.config import Settings
from app.main import create_app

SESSION = "testsession123"


def fake_brain(result):
    calls = []

    def respond(settings, business, treks, faqs, history, lead, channel):
        calls.append({"history": history, "lead": lead, "channel": channel, "treks": treks})
        return result(history) if callable(result) else result

    respond.calls = calls
    return respond


def answer(reply="Hi! Happy to help.", handoff=False, reason="", **lead):
    return {"reply": reply, "language": "en", "handoff": handoff, "handoff_reason": reason,
            "lead": {k: lead.get(k, "") for k in brain.LEAD_KEYS}}


def make(tmp_path, result=None, sent=None, **settings):
    s = Settings(db_path=str(tmp_path / "t.db"), gemini_api_key="k", **settings)
    sent = sent if sent is not None else []
    responder = fake_brain(result or answer())
    app = create_app(s, respond=responder, send_whatsapp=lambda st, to, text: sent.append((to, text)))
    return TestClient(app), responder, sent


# ------------------------------------------------------------------ web chat


def test_chat_replies_and_stores(tmp_path):
    client, responder, _ = make(tmp_path)
    res = client.post("/api/chat", json={"session_id": SESSION, "text": "How much is ABC?"})
    assert res.status_code == 200
    msgs = res.json()["messages"]
    assert [m["role"] for m in msgs] == ["guest", "bot"]
    assert msgs[1]["text"] == "Hi! Happy to help."
    assert responder.calls[0]["history"][-1]["text"] == "How much is ABC?"
    assert responder.calls[0]["treks"], "sample treks are loaded"


def test_bad_session_id_rejected(tmp_path):
    client, _, _ = make(tmp_path)
    assert client.post("/api/chat", json={"session_id": "x", "text": "hi"}).status_code == 400
    assert client.get("/api/chat/../../etc").status_code in (400, 404)


def test_handoff_stops_assistant_until_handed_back(tmp_path):
    client, responder, _ = make(tmp_path, answer("I'll ask the team.", handoff=True, reason="Discount request"))
    client.post("/api/chat", json={"session_id": SESSION, "text": "Discount please?"})
    conv = client.get("/api/conversations").json()["conversations"][0]
    assert conv["status"] == "needs_human" and conv["handoff_reason"] == "Discount request"

    client.post("/api/chat", json={"session_id": SESSION, "text": "Hello??"})
    assert len(responder.calls) == 1, "assistant stays quiet while the team has it"

    client.patch(f"/api/conversations/{conv['id']}", json={"status": "bot"})
    client.post("/api/chat", json={"session_id": SESSION, "text": "Ok thanks"})
    assert len(responder.calls) == 2


def test_staff_reply_reaches_web_guest(tmp_path):
    client, _, _ = make(tmp_path)
    client.post("/api/chat", json={"session_id": SESSION, "text": "hi"})
    conv_id = client.get("/api/conversations").json()["conversations"][0]["id"]
    assert client.post(f"/api/conversations/{conv_id}/reply", json={"text": "Namaste from the team"}).status_code == 200
    poll = client.get(f"/api/chat/{SESSION}?after=0").json()
    assert poll["messages"][-1] == {**poll["messages"][-1], "role": "staff", "text": "Namaste from the team"}
    assert poll["status"] == "human"


def test_lead_details_merge_and_are_never_blanked(tmp_path):
    turns = iter([answer(name="Anna Smith", trek="Mardi Himal Trek"),
                  answer(start_date="2027-03-10", group_size="2"),
                  answer()])
    client, _, _ = make(tmp_path, lambda history: next(turns))
    for text in ["I'm Anna, want Mardi", "March 10, 2 of us", "thanks"]:
        client.post("/api/chat", json={"session_id": SESSION, "text": text})
    leads = client.get("/api/leads").json()
    assert len(leads) == 1
    lead = leads[0]
    assert (lead["name"], lead["trek"], lead["start_date"], lead["group_size"]) == \
        ("Anna Smith", "Mardi Himal Trek", "2027-03-10", "2")
    csv = client.get("/api/leads.csv").text
    assert "Anna Smith" in csv


# ------------------------------------------------------------------ brain without / failing AI


def test_no_key_gives_holding_reply_and_handoff(tmp_path):
    s = Settings(db_path=str(tmp_path / "t.db"))
    client = TestClient(create_app(s))
    msgs = client.post("/api/chat", json={"session_id": SESSION, "text": "hello"}).json()["messages"]
    assert "team" in msgs[-1]["text"]
    conv = client.get("/api/conversations").json()["conversations"][0]
    assert conv["status"] == "needs_human"
    assert "GEMINI_API_KEY" in conv["last_error"]


def test_gemini_failure_falls_back_in_nepali():
    s = Settings(gemini_api_key="k")
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": {"message": "down"}})))
    out = brain.respond(s, {"office_hours": "9-6"}, [], [], [{"role": "guest", "text": "नमस्ते"}], None, "web", bad)
    assert out["handoff"] and out["language"] == "ne" and "down" in out["error"]


def test_gemini_answer_is_parsed_and_cleaned():
    reply = {"reply": "ABC is $740 each for 2.", "language": "EN", "handoff": False, "handoff_reason": "x",
             "lead": {"trek": "Annapurna Base Camp Trek", "group_size": "2"}}
    body = {"candidates": [{"content": {"parts": [{"text": "```json\n" + json.dumps(reply) + "\n```"}]}}]}
    seen = {}

    def handler(request):
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=body)

    out = brain.respond(Settings(gemini_api_key="k"), {"name": "Demo"}, [{"name": "ABC", "price": "$740"}], [],
                        [{"role": "guest", "text": "price for 2?"}], None, "whatsapp",
                        httpx.Client(transport=httpx.MockTransport(handler)))
    assert out["reply"].startswith("ABC") and out["language"] == "en"
    assert out["handoff_reason"] == "", "no reason without handoff"
    assert out["lead"]["group_size"] == "2" and out["lead"]["name"] == ""
    system = seen["payload"]["systemInstruction"]["parts"][0]["text"]
    assert "$740" in system and "WhatsApp" in system and "don't ask for it" in system


def test_backup_model_used_when_main_is_busy():
    ok = {"reply": "Hi!", "language": "en", "handoff": False, "handoff_reason": "", "lead": {}}
    asked = []

    def handler(request):
        asked.append(request.url.path.split("/")[-1])
        if "main" in request.url.path:
            return httpx.Response(429, json={"error": {"message": "quota"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(ok)}]}}]})

    s = Settings(gemini_api_key="k", gemini_model="main", gemini_fallback_model="backup")
    out = brain.respond(s, {}, [], [], [{"role": "guest", "text": "hi"}], None, "web",
                        httpx.Client(transport=httpx.MockTransport(handler)))
    assert out["reply"] == "Hi!" and "error" not in out
    assert asked == ["main:generateContent", "backup:generateContent"]


def test_empty_model_reply_becomes_handoff():
    assert brain.normalize({"reply": "", "handoff": False})["handoff"] is True


# ------------------------------------------------------------------ WhatsApp


def wa_payload(msg_id="wamid.1", text="Hi, Poon Hill price?", kind="text"):
    msg = {"from": "9779800000000", "id": msg_id, "type": kind}
    msg[kind] = {"body": text} if kind == "text" else {"id": "media1"}
    return {"entry": [{"changes": [{"value": {
        "contacts": [{"wa_id": "9779800000000", "profile": {"name": "Ram"}}], "messages": [msg]}}]}]}


WA = dict(whatsapp_token="t", whatsapp_phone_number_id="123", whatsapp_verify_token="verify-me")


def test_whatsapp_verify(tmp_path):
    client, _, _ = make(tmp_path, **WA)
    ok = client.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                 "hub.challenge": "42"})
    assert ok.status_code == 200 and ok.text == "42"
    bad = client.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "nope",
                                                  "hub.challenge": "42"})
    assert bad.status_code == 403


def test_whatsapp_message_answered_once_and_lead_gets_number(tmp_path):
    client, responder, sent = make(tmp_path, answer("Poon Hill is $320 each for 2 to 4.", trek="Poon Hill"), **WA)
    for _ in range(2):  # Meta may retry the same webhook
        assert client.post("/webhook/whatsapp", json=wa_payload()).status_code == 200
    assert sent == [("9779800000000", "Poon Hill is $320 each for 2 to 4.")]
    assert responder.calls[0]["channel"] == "whatsapp"
    lead = client.get("/api/leads").json()[0]
    assert lead["whatsapp"] == "+9779800000000" and lead["contact_name"] == "Ram"


def test_whatsapp_voice_note_goes_to_team(tmp_path):
    client, responder, sent = make(tmp_path, **WA)
    client.post("/webhook/whatsapp", json=wa_payload(kind="audio"))
    assert not responder.calls
    conv = client.get("/api/conversations").json()["conversations"][0]
    assert conv["status"] == "needs_human" and "voice" in conv["handoff_reason"]
    assert len(sent) == 1


def test_whatsapp_signature_checked(tmp_path):
    client, _, sent = make(tmp_path, whatsapp_app_secret="shh", **WA)
    body = json.dumps(wa_payload()).encode()
    assert client.post("/webhook/whatsapp", content=body, headers={"x-hub-signature-256": "sha256=bad"}).status_code == 401
    good = "sha256=" + hmac.new(b"shh", body, hashlib.sha256).hexdigest()
    assert client.post("/webhook/whatsapp", content=body, headers={"x-hub-signature-256": good,
                                                                   "content-type": "application/json"}).status_code == 200
    assert len(sent) == 1


def test_parse_ignores_status_updates():
    assert whatsapp.parse_messages({"entry": [{"changes": [{"value": {"statuses": [{"id": "x"}]}}]}]}) == []


# ------------------------------------------------------------------ admin: auth and editing


def test_admin_requires_login_when_token_set(tmp_path):
    client, _, _ = make(tmp_path, admin_token="secret")
    assert client.get("/api/conversations").status_code == 401
    assert client.get("/admin", follow_redirects=False).status_code in (302, 307)
    assert client.post("/api/login", json={"token": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"token": "secret"}).status_code == 200
    assert client.get("/api/conversations").status_code == 200
    assert client.get("/docs").status_code == 404


def test_edited_prices_reach_the_assistant(tmp_path):
    client, responder, _ = make(tmp_path)
    trek = next(t for t in client.get("/api/treks").json() if t["name"].startswith("Mardi"))
    client.put(f"/api/treks/{trek['id']}", json={**trek, "price": "$999 each"})
    hidden = next(t for t in client.get("/api/treks").json() if t["name"].startswith("Everest"))
    client.put(f"/api/treks/{hidden['id']}", json={**hidden, "active": False})
    client.post("/api/chat", json={"session_id": SESSION, "text": "Mardi price?"})
    treks = {t["name"]: t for t in responder.calls[0]["treks"]}
    assert treks["Mardi Himal Trek"]["price"] == "$999 each"
    assert "Everest Base Camp Trek" not in treks
    assert client.post("/api/treks", json={"name": ""}).status_code == 422


def test_business_and_faqs_round_trip(tmp_path):
    client, _, _ = make(tmp_path)
    biz = client.get("/api/business").json()
    client.put("/api/business", json={**biz, "name": "North Test Treks"})
    assert client.get("/api/info").json()["business_name"] == "North Test Treks"
    faqs = client.put("/api/faqs", json=[{"question": "Q?", "answer": "A."}, {"question": "", "answer": "x"}]).json()
    assert [f["question"] for f in faqs] == ["Q?"]


def test_staff_whatsapp_reply_error_is_explained(tmp_path):
    s = Settings(db_path=str(tmp_path / "t.db"), gemini_api_key="k", **WA)

    def failing_send(settings, to, text):
        raise RuntimeError("outside 24h window")

    client = TestClient(create_app(s, respond=fake_brain(answer()), send_whatsapp=failing_send))
    client.post("/webhook/whatsapp", json=wa_payload())
    conv_id = client.get("/api/conversations").json()["conversations"][0]["id"]
    res = client.post(f"/api/conversations/{conv_id}/reply", json={"text": "hello"})
    assert res.status_code == 502 and "24 hours" in res.json()["detail"]


@pytest.mark.parametrize("bad", ["=HYPERLINK(1)", "+1", "@x"])
def test_csv_neutralizes_formulas(tmp_path, bad):
    client, _, _ = make(tmp_path, answer(name=bad))
    client.post("/api/chat", json={"session_id": SESSION, "text": "hi"})
    assert f"'{bad}" in client.get("/api/leads.csv").text
