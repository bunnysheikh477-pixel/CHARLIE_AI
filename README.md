# Vision

Vision is a desktop assistant with voice control, wake-word detection, optional
face authentication, a local system/web command palette, contacts, a profile,
and optional MongoDB-backed chat history.

The user interface is a **Next.js 15 + React 19 + TypeScript** app. It talks to
the existing Python assistant core through a **FastAPI** REST + WebSocket
bridge, replacing the old Eel/jQuery desktop UI.

## Architecture

```
frontend/ (Next.js)  ──HTTP /api/*──▶  server/ (FastAPI)  ──▶  Engine/ (assistant core)
        ▲                                      │
        └────────── WebSocket /ws/events ◀─────┘
```

- `frontend/` - Next.js App Router UI (orb screen, start/auth flow, chat drawer,
  settings, wake-word status). It is exported as static files, so the same build
  runs on Vercel or is served by FastAPI.
- `server/` - FastAPI app exposing REST endpoints and a WebSocket event stream.
  When `frontend/out` exists, it also serves the exported UI.
- `Engine/` - the original assistant logic: commands, voice, wake word, SQLite
  CRUD, MongoDB chat history.
- `www/` - the legacy Eel frontend, kept for reference only.
- `models/` - optional custom openWakeWord model files.

## Directory map

```
CHARLIE_AI/
├─ frontend/                 Next.js + TypeScript app
│  ├─ app/                   layout, page, global styles
│  ├─ components/            UI components
│  ├─ hooks/                  WebSocket hook
│  └─ lib/                   typed API client, config, types
├─ server/                   FastAPI bridge
│  ├─ app.py                 app factory, CORS, WebSocket route
│  ├─ routers/               chat, wakeword, history, contacts, commands, profile
│  ├─ services/auth.py       optional face auth
│  └─ run.py                 uvicorn entry point
├─ Engine/                   assistant core
├─ settings/                 face-auth settings/database
├─ main.py                   local desktop launcher
├─ requirements.txt          full desktop dependencies
├─ requirements-server.txt   minimal hosted-server dependencies
└─ render.yaml / Procfile    deployment helpers
```

## Prerequisites

- Python 3.11+ (desktop install uses the existing virtualenv at `venv/`)
- Node.js 20+
- Windows for wake word, TTS/STT, face auth, and opening desktop apps
- Optional: MongoDB for chat history

## Local development

Run the backend and frontend in two terminals.

### 1. Backend

```powershell
# From the repository root
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

`main.py` starts uvicorn on <http://127.0.0.1:8000> and opens the UI URL after
a short delay. During two-terminal development, set
`VISIONQUEST_FRONTEND_URL=http://localhost:3000` so the browser opens the
Next.js dev server even when `frontend/out` exists. Skip the browser window with
`VISIONQUEST_NO_BROWSER=1` or run uvicorn directly:

```powershell
python -m server.run
```

Interactive API docs: <http://127.0.0.1:8000/docs>

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>.

The frontend defaults to `http://localhost:8000` for the API and derives the
WebSocket URL. To override, create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
# NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws/events
```

### 3. Single-process mode

Build the UI once and let FastAPI serve it:

```powershell
npm --prefix frontend run build
python main.py
```

Open <http://127.0.0.1:8000>. This is also the path used by the packaged
desktop build. To preview only the exported files, run
`npm --prefix frontend run preview`.

Root convenience scripts delegate to the frontend:

```powershell
npm run dev
npm run build
npm run preview
npm run typecheck
```

## Configuration

Copy `.env.example` to `.env` and adjust as needed. The most relevant values:

| Variable | Purpose |
| --- | --- |
| `VISIONQUEST_API_HOST` / `VISIONQUEST_API_PORT` | Backend bind address/port. `PORT` wins when set. |
| `VISIONQUEST_CORS_ORIGINS` | Comma-separated browser origins allowed by CORS. |
| `VISIONQUEST_APP_DATA_DIR` | Override the data directory (SQLite, settings, temp). Useful for persistent server disks. |
| `VISIONQUEST_FRONTEND_URL` | URL opened by `main.py` (auto-detected by default). |
| `VISIONQUEST_FRONTEND_DIST` | Optional path to the exported Next.js build served by FastAPI. |
| `VISIONQUEST_FACE_AUTH` | `0` disables camera probing; face auth falls back to manual launch. |
| `MONGODB_URI` | Enables chat history when set. |
| `MONGODB_DB_NAME` / `MONGODB_CHAT_COLLECTION` | MongoDB database/collection names. |
| `XAI_API_KEY` | Enables Grok (xAI) free-form, human-sounding chat replies. |
| `XAI_MODEL` | Grok model name (default `grok-4.7`). |
| `VISIONQUEST_WAKEWORD_*` | Wake-word model, threshold, VAD, framework, device. |
| `VISIONQUEST_VOICE_*` | TTS voice, rate, volume. |
| `NEXT_PUBLIC_API_BASE_URL` | API origin used by the frontend. |
| `NEXT_PUBLIC_WS_URL` | Optional WebSocket override. |

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Health and desktop-feature flag. |
| `POST` | `/api/chat` | Run a typed command. |
| `POST` | `/api/chat/voice` | Record and run one voice command. |
| `GET` | `/api/chat/greeting` | Human-sounding opening greeting (Grok or fallback). |
| `GET` | `/api/auth/status` | Face-auth availability/registration. |
| `POST` | `/api/auth/face` | Run face authentication/registration. |
| `GET/POST/DELETE` | `/api/contacts` | Manage contacts. |
| `GET/POST/DELETE` | `/api/commands/system` | Manage system commands. |
| `GET/POST/DELETE` | `/api/commands/web` | Manage web commands. |
| `GET/PUT` | `/api/profile` | Read/update the owner profile. |
| `GET` | `/api/wakeword/status` | Assistant/wake-word state. |
| `POST` | `/api/wakeword/{start,stop,mute,toggle-mute,wake,sleep}` | Control the wake-word service. |
| `GET` | `/api/history/status` | MongoDB history status. |
| `GET/POST/DELETE` | `/api/history` | Read/toggle/clear saved history. |
| `WS` | `/ws/events` | Assistant events (`message`, `assistant_state`, `wake_detected`, ...). |

## Notes

- **Conversational chat (Grok):** set `XAI_API_KEY` to have free-form messages
  answered by xAI's Grok model with short rolling context. Without a key, local
  commands still work and the UI falls back to rule-based replies.
- **Face authentication** is optional. On hosted Linux servers it reports
  `available: false` and the UI shows a manual launch button.
- **Wake word** requires the optional packages in
  `requirements-wakeword.txt` and a model in `models/`. The service starts when
  the UI enters the main screen.
- **Voice commands** require a microphone, PyAudio, and SpeechRecognition on the
  machine running the backend.
- **MongoDB** is fail-safe: when it is unreachable, commands still work and
  history status reports the connection error.
- The Next.js app is exported as static files (`output: "export"`) so it can be
  hosted on Vercel or served directly by FastAPI from `frontend/out`.

## Deployment

See [docs/deployment.md](docs/deployment.md) for Vercel (frontend) and
Render/Railway (backend) instructions.
