# Ticketing System

A support desk that classifies incoming tickets, answers them from a Pinecone knowledge base, and escalates sensitive or unresolved cases to a human by email.

The Next.js app runs on port 3000. The FastAPI backend runs on port 5001.

## How a ticket is handled

1. The user submits a request from the dashboard.
2. A classifier assigns a category and department: IAM, Technical Support, HR, System Support, or General.
3. The matching specialist looks up the Pinecone namespace for that department and drafts a reply with `gpt-4o-mini`.
4. A drafting step formats the reply in Markdown.
5. Security-related wording, missing knowledge-base answers, and other escalation rules mark the ticket for a human. When Gmail is configured, the escalation agent emails the department.
6. The ticket, its status, and the agent steps are stored in `Backend/tickets/`.

## Project layout

```
Backend/                 FastAPI app, agents, and ticket JSON storage
Frontend/ticketing_system/   Next.js UI
```

| Path | Role |
| --- | --- |
| `Backend/app/main.py` | HTTP API |
| `Backend/crew_config.py` | Classification, specialist replies, drafting, escalation |
| `Backend/app/utils/vector_db.py` | Pinecone search |
| `Backend/app/utils/email_service.py` | Gmail send |
| `Backend/tickets/` | Saved tickets and escalation events |

## Requirements

- Python 3.9+
- Node.js 18+
- An OpenAI API key
- A Pinecone index (embeddings use `text-embedding-3-large` at 1024 dimensions; the default index name is `crew-ticketing-faq`)
- A Google Cloud OAuth client with the Gmail API, if you want escalation email

## Setup

From the repo root:

```bash
cd Backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `Backend/.env`. Variable names are listed in `Backend/.env.example`. `OPENAI_API_KEY` is required; the API process exits on startup without it. Pinecone and Gmail are optional: the API still starts, and escalation email is skipped when Gmail is not configured.

`.env`, token files, and credential JSON files are gitignored. Do not commit them.

To create a Gmail refresh token, set `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET`, then run:

```bash
python scripts/get_gmail_token.py
```

Copy the printed refresh token into `GMAIL_REFRESH_TOKEN`.

Install the frontend:

```bash
cd ../Frontend/ticketing_system
npm install
```

## Run

Start the API from `Backend` with the virtualenv active:

```bash
python -m app.main
```

The health check is `GET http://localhost:5001/` and returns `{"status": "CrewAI Backend Running"}`.

In another terminal:

```bash
cd Frontend/ticketing_system
npm run dev
```

Open `http://localhost:3000`. The local sign-in screen accepts `user@it.com` / `user` and stores that session in the browser. It is not a real account system.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Health check |
| `POST` | `/api/ticket` | Submit a ticket. Body: `query`, optional `title`, `ticket_id`, `max_tokens` |
| `GET` | `/api/tickets` | List stored tickets |
| `GET` | `/api/tickets/{ticket_id}` | Fetch one ticket |
| `PUT` | `/api/tickets/{ticket_id}` | Update status, progress, or the AI reply |
| `GET` | `/api/send-escalation-email/{ticket_id}` | Send a user-initiated escalation email |

The UI calls the API at `http://localhost:5001` (`Frontend/ticketing_system/lib/api.ts`).

## Knowledge base namespaces

| Department | Pinecone namespace |
| --- | --- |
| IAM | `account-access` |
| Technical Support | `technical` |
| HR | `hr-policy` |
| System Support | `system-request` |
| General | `other` |
