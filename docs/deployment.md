# Deployment

The app deploys as two pieces:

1. **Frontend** - Next.js app in `frontend/` (Vercel or any Node host).
2. **Backend** - FastAPI app in `backend/server/` (Render, Railway, or any Python host).

The frontend only needs the public API URL. The backend keeps the existing
SQLite/MongoDB data and assistant logic.

## 1. Deploy the backend (Render)

A `render.yaml` blueprint is included at the repository root.

### Blueprint flow

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint** and select the repository.
3. Render reads `render.yaml` and creates the `vision-api` service using:
   - Build: `pip install -r backend/requirements-server.txt`
   - Start: `uvicorn backend.server.app:app --host 0.0.0.0 --port $PORT`
   - Health check: `/api/health`
4. Set `VISIONQUEST_CORS_ORIGINS` to the deployed frontend origin, for example
   `https://vision.vercel.app`.
5. Optionally set `MONGODB_URI` to enable chat history.

### Manual Render setup

| Setting | Value |
| --- | --- |
| Environment | Python 3 |
| Build command | `pip install -r backend/requirements-server.txt` |
| Start command | `uvicorn backend.server.app:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/api/health` |

Environment variables:

| Variable | Value |
| --- | --- |
| `VISIONQUEST_CORS_ORIGINS` | `https://<your-frontend-domain>` |
| `VISIONQUEST_FACE_AUTH` | `0` |
| `MONGODB_URI` | Optional MongoDB connection string |
| `MONGODB_DB_NAME` | `visionquest` |
| `XAI_API_KEY` | Optional Grok key for human-sounding chat replies |
| `XAI_MODEL` | `grok-4.7` |
| `VISIONQUEST_APP_DATA_DIR` | Persistent-disk mount path (only if a disk is attached) |

> **Do not install `backend/requirements.txt` on Linux.** It contains Windows-only and
> audio/video packages. `backend/requirements-server.txt` is the hosted subset.

### Persistent data

SQLite data (`visionquest.db`) and the chat-history preference live in the app
data directory. On Render's free plan the filesystem is ephemeral, so profile,
contacts, and command changes reset on redeploy/restart.

To persist them:

1. Attach a Render persistent disk (for example at `/var/data`).
2. Set `VISIONQUEST_APP_DATA_DIR=/var/data`.
3. Redeploy. The backend creates the database there on startup.

On Railway, add a volume and set the same variable to the mount path.

### Face auth, voice, and wake word on a server

These desktop features need local hardware:

- Face auth requires a camera and OpenCV; keep `VISIONQUEST_FACE_AUTH=0` on
  hosted servers. The UI falls back to manual launch.
- Voice commands require a microphone and PyAudio on the backend host.
- Wake word requires `backend/requirements-wakeword.txt` plus a model file in
  `backend/models/`
  (and an audio device). On a headless server the UI still works for text, but
  wake-word start reports an error in the status bar.

The REST API remains fully usable without these features.

## 2. Deploy the frontend (Vercel)

1. Import the repository in Vercel.
2. Set **Root Directory** to `frontend`.
3. Framework preset: **Next.js** (build `npm run build`; the app uses
   `output: "export"`, so Vercel serves the static `out` directory).
4. Add environment variables:

| Variable | Value |
| --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<your-backend>.onrender.com` |
| `NEXT_PUBLIC_WS_URL` | `wss://<your-backend>.onrender.com/ws/events` |

`NEXT_PUBLIC_WS_URL` is optional; it is derived from the API URL by replacing
`http` with `ws`. Set it explicitly when a proxy or custom domain is involved.

5. Deploy, then update the backend's `VISIONQUEST_CORS_ORIGINS` with the final
   Vercel domain and redeploy the backend.

### Preview deployments

Vercel preview URLs change per deployment. Either:

- add each preview origin to `VISIONQUEST_CORS_ORIGINS`, or
- set `VISIONQUEST_CORS_ORIGINS=*` for testing (note that this disables
  credentialed CORS requests; the app does not use cookies).

## 3. Railway

A `Procfile` is included:

```
web: uvicorn backend.server.app:app --host 0.0.0.0 --port $PORT
```

Set the same environment variables as Render. Railway provides `PORT`
automatically. Use a volume plus `VISIONQUEST_APP_DATA_DIR` if SQLite data must
survive restarts. Set its build command to
`pip install -r backend/requirements-server.txt`.

## 4. Local production check

```powershell
# Build the static UI once
npm --prefix frontend run build

# Backend (also serves frontend/out)
.\venv\Scripts\Activate.ps1
pip install -r backend/requirements-server.txt
uvicorn backend.server.app:app --host 0.0.0.0 --port 8000
```

Then open <http://localhost:8000> and confirm:

- `/api/health` returns `{"status":"ok", ...}`
- the start screen appears and the active persona launches
- a typed command produces a reply
- Settings loads profile, contacts, and commands

## Privacy Mode

Say or type **“hide your identity”** (also “hide ur identity”) to enable
Privacy Mode. The normal environment identifies as Vision and uses an available
male voice; Privacy Mode identifies as Wanda and selects an available female
voice. The exact voice depends on the voices installed by the operating system.
The app uses Vision's blue theme normally and switches to Wanda's red theme
while Privacy Mode is on.
Say or type **“show your identity”** to turn it off.

Privacy Mode masks profile/contact/chat details in the UI, pauses Grok, live
news, MongoDB chat history, outbound calling, online music, and external website
launches. Local PC actions remain available when PC Access is enabled; shutdown,
restart, sleep, shell commands, deletes, overwrites, and process termination
still require confirmation when that safeguard is enabled. Time queries remain
available, and Notepad notes are saved under the app-data `notes` folder before
being opened.

Voice input in Privacy Mode uses local PocketSphinx recognition when that
optional package is installed. If it is unavailable, the microphone action
explains that limitation and typed local commands remain available. This setting is
stored under the backend app-data directory and applies to the whole backend
instance, so all clients of a shared deployment see the same mode. It does not
change Windows networking, firewall rules, IP addresses, or cancel requests
already in progress; the frontend-to-backend connection remains available.
