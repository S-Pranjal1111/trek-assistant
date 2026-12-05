# Trek Assistant

An assistant that answers guest messages for a trekking agency, on WhatsApp and in a website chat, in English and Nepali, at any hour.

- **Answers only from the agency's own information**: treks, prices, itineraries, policies and FAQs, which the team edits on a web page.
- **Hands off to a person** for discounts, custom quotes, anything it doesn't know, complaints or emergencies, voice notes and photos, or when a guest is ready to book. Then it stops replying until the team hands the chat back.
- **Collects booking details** (name, trek, start date, group size, WhatsApp number) into a leads list, which can be downloaded as CSV.
- **Never confirms bookings or takes payments.**
- If the AI is down or not set up, the guest gets a polite "our team will reply" and the chat goes to the team. Nothing is lost.

## Pages

| Page | Who | What |
|---|---|---|
| `/` | Guests | Website chat (also the demo) |
| `/admin` | Team | Conversations, leads, treks & prices, agency info and FAQs |
| `/webhook/whatsapp` | Meta | WhatsApp Cloud API webhook |

## Run it locally

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env      # then add GEMINI_API_KEY
uvicorn app.main:create_app --factory --port 8010 --reload
```

Open http://127.0.0.1:8010 for the chat and http://127.0.0.1:8010/admin for the team pages. The first run fills in sample treks with **sample prices**. To start fresh, delete `data/assistant.db`.

## Settings (`.env`)

| Setting | What it does |
|---|---|
| `GEMINI_API_KEY` | Turns the AI on. Free key at https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | Default `gemini-2.5-flash` (about 1.5 s per reply) |
| `GEMINI_FALLBACK_MODEL` | Tried when the main model is busy or over its free limit. Default `gemini-flash-lite-latest` |
| `ADMIN_TOKEN` | Password for `/admin`. **Required once it's online.** |
| `DB_PATH` | SQLite file, default `data/assistant.db` |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` | From the Meta app's WhatsApp > API setup page |
| `WHATSAPP_VERIFY_TOKEN` | Any random string; paste the same one into Meta's webhook settings |
| `WHATSAPP_APP_SECRET` | Meta app secret, used to check webhook signatures |

## Connecting WhatsApp

1. Create a Meta app with the WhatsApp product, and add the business's phone number.
2. Deploy this app online over HTTPS (for example Render or Railway, start command `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT`).
3. In Meta's webhook settings, set the callback URL to `https://<your-app>/webhook/whatsapp`, put in the verify token, and subscribe to `messages`.
4. Set the WhatsApp settings above and restart.

WhatsApp only allows free-form replies within 24 hours of the guest's last message. The team inbox shows an error if a reply is sent later than that.

## Tests

```powershell
pytest
```
