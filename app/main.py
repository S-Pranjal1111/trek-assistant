"""Trek Assistant: answers guest messages for a trekking agency on WhatsApp and a website chat."""

import csv
import hashlib
import hmac
import io
import json
import re
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import brain, whatsapp
from .config import Settings
from .db import BUSINESS_FIELDS, DB, LEAD_FIELDS
from .seed import seed_if_empty

STATIC = Path(__file__).parent / "static"
COOKIE = "ta_admin"
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def create_app(settings: Settings | None = None, respond=None, send_whatsapp=None) -> FastAPI:
    settings = settings or Settings.from_env()
    db = DB(settings.db_path)
    seed_if_empty(db)
    respond = respond or brain.respond
    send_whatsapp = send_whatsapp or whatsapp.send_text
    app = FastAPI(title="Trek Assistant", docs_url="/docs" if not settings.admin_token else None)
    app.state.db = db
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    # ------------------------------------------------------------ the core: one guest message in, reply out

    def handle_guest_message(channel: str, contact: str, text: str, contact_name: str = "",
                             external_id: str | None = None, media: str = "") -> dict | None:
        """Store the guest's message and, if the assistant is in charge, store its reply.

        Returns the assistant's reply message, or None when there is nothing to send (duplicate webhook,
        or a person from the team is handling the conversation).
        """
        conv = db.get_or_create_conversation(channel, contact, contact_name)
        stored_text = text if not media else (f"[Sent {media}] {text}".strip())
        if db.add_message(conv["id"], "guest", stored_text, external_id) is None:
            return None  # WhatsApp sometimes delivers the same webhook twice
        if conv["status"] in ("needs_human", "human"):
            return None  # the team has this conversation; the assistant stays quiet
        if conv["status"] == "closed":
            db.update_conversation(conv["id"], status="bot", handoff_reason="")

        business = db.get_business()
        if media and not text:
            result = {**brain.holding_reply("", business.get("office_hours", "")),
                      "handoff_reason": f"Guest sent {media}, which the assistant can't read."}
        else:
            history = db.list_messages(conv["id"], limit=20)
            result = respond(settings, business, db.list_treks(active_only=True), db.list_faqs(), history,
                             db.get_lead(conv["id"]), channel)

        lead_info = dict(result.get("lead") or {})
        if channel == "whatsapp" and any(lead_info.values()):
            lead_info["whatsapp"] = lead_info.get("whatsapp") or f"+{contact}"
        db.merge_lead(conv["id"], lead_info)

        updates = {"language": result.get("language", ""), "last_error": result.get("error", "")}
        if result.get("handoff"):
            updates.update(status="needs_human",
                           handoff_reason=result.get("handoff_reason") or "The assistant asked for a person.")
        db.update_conversation(conv["id"], **updates)
        return db.add_message(conv["id"], "bot", result["reply"])

    # ------------------------------------------------------------ admin login

    def admin_cookie_value() -> str:
        return hmac.new(settings.admin_token.encode(), b"trek-assistant-admin", hashlib.sha256).hexdigest()

    def is_admin(request: Request) -> bool:
        if not settings.admin_token:
            return True
        return hmac.compare_digest(request.cookies.get(COOKIE, ""), admin_cookie_value())

    def require_admin(request: Request) -> None:
        if not is_admin(request):
            raise HTTPException(401, "Please log in")

    class Login(BaseModel):
        token: str

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        if not settings.admin_token or not hmac.compare_digest(body.token.strip(), settings.admin_token):
            raise HTTPException(401, "Wrong password")
        response.set_cookie(COOKIE, admin_cookie_value(), httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=60 * 60 * 24 * 30)
        return {"ok": True}

    @app.post("/api/logout")
    def logout(response: Response):
        response.delete_cookie(COOKIE)
        return {"ok": True}

    # ------------------------------------------------------------ pages

    @app.get("/", include_in_schema=False)
    def chat_page():
        return FileResponse(STATIC / "chat.html")

    @app.get("/admin", include_in_schema=False)
    def admin_page(request: Request):
        if not is_admin(request):
            return RedirectResponse("/admin/login")
        return FileResponse(STATIC / "admin.html")

    @app.get("/admin/login", include_in_schema=False)
    def login_page():
        return FileResponse(STATIC / "login.html")

    @app.get("/api/info")
    def info():
        b = db.get_business()
        return {"business_name": b["name"], "ai": "gemini" if settings.gemini_api_key else "off",
                "whatsapp": settings.whatsapp_enabled, "admin_protected": bool(settings.admin_token)}

    # ------------------------------------------------------------ website chat (also the demo)

    recent = defaultdict(deque)

    def rate_limited(key: str, limit: int = 15, window: float = 60.0) -> bool:
        q, t = recent[key], time.monotonic()
        while q and t - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(t)
        return False

    class ChatIn(BaseModel):
        session_id: str
        text: str = Field(min_length=1, max_length=2000)

    def check_session(session_id: str) -> None:
        if not SESSION_RE.match(session_id):
            raise HTTPException(400, "Bad session id")

    def public(msg: dict) -> dict:
        return {"id": msg["id"], "role": msg["role"], "text": msg["text"], "created_at": msg["created_at"]}

    @app.post("/api/chat")
    def chat(body: ChatIn, request: Request):
        check_session(body.session_id)
        client_ip = request.client.host if request.client else "?"
        if rate_limited(body.session_id) or rate_limited(client_ip, limit=40):
            raise HTTPException(429, "Too many messages, please wait a minute.")
        text = body.text.strip()
        if not text:
            raise HTTPException(422, "Empty message")
        handle_guest_message("web", body.session_id, text)
        conv = db.get_or_create_conversation("web", body.session_id)
        return {"status": conv["status"], "messages": [public(m) for m in db.list_messages(conv["id"])]}

    @app.get("/api/chat/{session_id}")
    def chat_poll(session_id: str, after: int = 0):
        check_session(session_id)
        conv = db.get_or_create_conversation("web", session_id)
        return {"status": conv["status"], "messages": [public(m) for m in db.list_messages(conv["id"], after)]}

    # ------------------------------------------------------------ WhatsApp webhook

    @app.get("/webhook/whatsapp", include_in_schema=False)
    def whatsapp_verify(mode: str = Query("", alias="hub.mode"), token: str = Query("", alias="hub.verify_token"),
                        challenge: str = Query("", alias="hub.challenge")):
        if mode == "subscribe" and settings.whatsapp_verify_token and \
                hmac.compare_digest(token, settings.whatsapp_verify_token):
            return PlainTextResponse(challenge)
        raise HTTPException(403, "Verification failed")

    def process_whatsapp(messages: list[dict]) -> None:
        for m in messages:
            media = "" if m["type"] in ("text", "button", "interactive") else whatsapp.describe_media(m["type"])
            reply = handle_guest_message("whatsapp", m["from"], m["text"], m["name"], m["id"], media)
            if reply and settings.whatsapp_enabled:
                try:
                    send_whatsapp(settings, m["from"], reply["text"])
                except Exception as exc:
                    conv = db.get_or_create_conversation("whatsapp", m["from"])
                    db.update_conversation(conv["id"], last_error=str(exc)[:300])

    @app.post("/webhook/whatsapp", include_in_schema=False)
    async def whatsapp_incoming(request: Request, background: BackgroundTasks):
        body = await request.body()
        if not whatsapp.valid_signature(settings.whatsapp_app_secret, body,
                                        request.headers.get("x-hub-signature-256")):
            raise HTTPException(401, "Bad signature")
        try:
            payload = json.loads(body or b"{}")
        except ValueError:
            raise HTTPException(400, "Bad JSON")
        background.add_task(process_whatsapp, whatsapp.parse_messages(payload))
        return {"ok": True}  # answer Meta fast; the AI reply is sent in the background

    # ------------------------------------------------------------ staff inbox

    admin = [Depends(require_admin)]

    @app.get("/api/conversations", dependencies=admin)
    def conversations():
        convs = db.list_conversations()
        counts = defaultdict(int)
        for c in convs:
            counts[c["status"]] += 1
        return {"conversations": convs, "counts": counts}

    @app.get("/api/conversations/{conv_id}", dependencies=admin)
    def conversation(conv_id: int):
        conv = db.get_conversation(conv_id)
        if not conv:
            raise HTTPException(404, "Not found")
        return {"conversation": conv, "messages": db.list_messages(conv_id), "lead": db.get_lead(conv_id)}

    class StaffReply(BaseModel):
        text: str = Field(min_length=1, max_length=4000)

    @app.post("/api/conversations/{conv_id}/reply", dependencies=admin)
    def staff_reply(conv_id: int, body: StaffReply):
        conv = db.get_conversation(conv_id)
        if not conv:
            raise HTTPException(404, "Not found")
        text = body.text.strip()
        if conv["channel"] == "whatsapp":
            if not settings.whatsapp_enabled:
                raise HTTPException(400, "WhatsApp is not connected yet")
            try:
                send_whatsapp(settings, conv["contact"], text)
            except Exception as exc:
                raise HTTPException(502, f"Could not send on WhatsApp: {exc}. WhatsApp only allows free-form "
                                         "replies within 24 hours of the guest's last message.")
        msg = db.add_message(conv_id, "staff", text)
        db.update_conversation(conv_id, status="human", last_error="")
        return msg

    class StatusIn(BaseModel):
        status: str

    @app.patch("/api/conversations/{conv_id}", dependencies=admin)
    def set_status(conv_id: int, body: StatusIn):
        if not db.get_conversation(conv_id):
            raise HTTPException(404, "Not found")
        try:
            db.update_conversation(conv_id, status=body.status,
                                   **({"handoff_reason": ""} if body.status == "bot" else {}))
        except ValueError:
            raise HTTPException(422, "Unknown status")
        return db.get_conversation(conv_id)

    # ------------------------------------------------------------ leads

    @app.get("/api/leads", dependencies=admin)
    def leads():
        return db.list_leads()

    @app.patch("/api/leads/{lead_id}", dependencies=admin)
    def lead_status(lead_id: int, body: StatusIn):
        try:
            ok = db.set_lead_status(lead_id, body.status)
        except ValueError:
            raise HTTPException(422, "Unknown status")
        if not ok:
            raise HTTPException(404, "Not found")
        return {"ok": True}

    @app.get("/api/leads.csv", dependencies=admin)
    def leads_csv():
        out = io.StringIO()
        cols = ["created_at", "status", *LEAD_FIELDS, "channel", "contact_name"]
        writer = csv.DictWriter(out, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for row in db.list_leads():
            writer.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+-@" else v) for k, v in row.items()})
        return Response("﻿" + out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=leads.csv"})

    # ------------------------------------------------------------ the agency's information

    @app.get("/api/business", dependencies=admin)
    def get_business():
        return db.get_business()

    @app.put("/api/business", dependencies=admin)
    def put_business(body: dict):
        return db.save_business({k: body.get(k, "") for k in BUSINESS_FIELDS})

    @app.get("/api/treks", dependencies=admin)
    def treks():
        return db.list_treks()

    @app.post("/api/treks", dependencies=admin)
    def add_trek(body: dict):
        try:
            return db.save_trek(body)
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    @app.put("/api/treks/{trek_id}", dependencies=admin)
    def edit_trek(trek_id: int, body: dict):
        try:
            return db.save_trek(body, trek_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        except KeyError:
            raise HTTPException(404, "Not found")

    @app.delete("/api/treks/{trek_id}", dependencies=admin)
    def remove_trek(trek_id: int):
        if not db.delete_trek(trek_id):
            raise HTTPException(404, "Not found")
        return {"ok": True}

    @app.get("/api/faqs", dependencies=admin)
    def faqs():
        return db.list_faqs()

    @app.put("/api/faqs", dependencies=admin)
    def put_faqs(body: list[dict]):
        return db.replace_faqs(body)

    return app
