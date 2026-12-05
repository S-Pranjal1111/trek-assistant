"""WhatsApp Cloud API (Meta): read incoming webhook messages and send text replies."""

import hashlib
import hmac

import httpx


def valid_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    """Meta signs every webhook with the app secret. Without a secret set, signatures are not checked."""
    if not app_secret:
        return True
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def parse_messages(payload: dict) -> list[dict]:
    """Pull guest messages out of a webhook payload. Status updates (sent, read) are ignored."""
    found = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in value.get("contacts") or []}
            for msg in value.get("messages") or []:
                kind = msg.get("type", "")
                if kind == "text":
                    text = (msg.get("text") or {}).get("body", "")
                elif kind == "button":
                    text = (msg.get("button") or {}).get("text", "")
                elif kind == "interactive":
                    inter = msg.get("interactive") or {}
                    text = (inter.get("button_reply") or inter.get("list_reply") or {}).get("title", "")
                else:
                    text = ""
                caption = (msg.get(kind) or {}).get("caption", "") if isinstance(msg.get(kind), dict) else ""
                found.append({
                    "id": msg.get("id"),
                    "from": msg.get("from", ""),
                    "name": names.get(msg.get("from"), ""),
                    "type": kind,
                    "text": text or caption,
                })
    return [m for m in found if m["id"] and m["from"]]


def describe_media(kind: str) -> str:
    labels = {"audio": "a voice message", "image": "a photo", "video": "a video", "document": "a document",
              "sticker": "a sticker", "location": "a location", "contacts": "a contact card"}
    return labels.get(kind, f"a {kind or 'message'}")


def send_text(settings, to: str, text: str, client: httpx.Client | None = None) -> None:
    url = (f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
           f"{settings.whatsapp_phone_number_id}/messages")
    payload = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to,
               "type": "text", "text": {"preview_url": False, "body": text[:4096]}}
    own_client = client is None
    client = client or httpx.Client(timeout=20)
    try:
        res = client.post(url, json=payload, headers={"Authorization": f"Bearer {settings.whatsapp_token}"})
    finally:
        if own_client:
            client.close()
    if res.status_code >= 300:
        try:
            detail = res.json()["error"]["message"]
        except Exception:
            detail = res.text[:200]
        raise RuntimeError(f"WhatsApp error {res.status_code}: {detail}")
