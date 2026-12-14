# Remaining Work

A living checklist of what is done and what is still missing in Wanda. Update
this file as items are finished.

## Recently completed

- [x] Grok (xAI) conversational replies with a short rolling context.
- [x] `GROK_API_KEY` is accepted as an alias for `XAI_API_KEY`, and
      `backend/.env` is now loaded reliably at startup.
- [x] Validated the default model (`grok-4.7`) and a live greeting against the
      xAI API.
- [x] Human-sounding opening greeting (Grok, with a time-aware fallback).
- [x] Every assistant message shown in the UI is spoken in the browser
      (`speechSynthesis`), including the greeting and local command results.
- [x] Chat history no longer opens automatically after a reply. It is opened and
      closed with the side toggle button.
- [x] The latest reply/greeting is shown on the home orb screen.
- [x] Smaller input placeholder text.
- [x] Saying or typing **“vision stop”** cancels the current command, stops
      speech, closes overlays and returns to the main orb screen. There is no
      Stop button; the command is the only way to interrupt Wanda.
- [x] Fixed the double-voice glitch (one male + one female). Desktop TTS is off
      by default, and the browser now resolves exactly one **male** English
      voice per reply. The old voice lookup could queue the same reply twice
      with the system default and a female voice, which is also fixed.
- [x] Redesigned the chat drawer with day dividers, avatars, timestamps, typing
      state, suggestion chips and quick actions.
- [x] New quick menu: new chat, daily news, settings, profile, weekly history
      formatting and clean history.
- [x] Daily news panel backed by `/api/news` (Google News RSS, 15-minute cache,
      topic tabs) plus a spoken “news” command.
- [x] Complete calling settings at `/api/call`: Phone Link, WhatsApp and Twilio
      providers, default country code, spoken message, quick call, and calls by
      contact name, phone number or a random saved contact.
- [x] Weekly chat history formatting: archive to weekly digests or clean old
      messages automatically at each ISO week change, with a manual “Format now”.

## Needs attention

### Configuration
- [ ] Add a real `XAI_API_KEY` (or `GROK_API_KEY`) to `backend/.env` or to the
      Render environment. Without it, chat falls back to rule-based replies.
- [ ] Keep `backend/.env` out of git. Rotate any key that has been shared.
- [ ] On hosted servers set `VISIONQUEST_FACE_AUTH=0` and use
      `backend/requirements-server.txt` (not `backend/requirements.txt`).

### Running locally
- [ ] Build the UI before single-process mode: `npm --prefix frontend run build`.
- [ ] Run `python -m backend.main` from the repository root (not from
      `backend/`), then open <http://127.0.0.1:8000>.
- [ ] Browser speech needs a voice installed in the OS/browser. If nothing is
      spoken, check the browser's speech settings.

### Voice and wake word
- [ ] Wake word only works on Windows with `backend/requirements-wakeword.txt`,
      a model in `backend/models/`, and a working microphone.
- [ ] Wake-word replies now rely on the open browser tab for audio. Add a
      server-side TTS fallback if the app must talk with the tab closed.
- [ ] The microphone button needs PyAudio and SpeechRecognition; test with a
      selected input device.
- [ ] Add a voice picker and a mute-TTS control in Settings.

### Face authentication
- [ ] Face auth needs a camera and the desktop requirements. It reports
      `available: false` on Linux/Render, so the UI falls back to manual launch.
- [ ] Document the registration flow and the `VISIONQUEST_AUTH_*` settings.

### Chat history (MongoDB)
- [ ] MongoDB is optional and fails safe. Point `MONGODB_URI` at a real cluster
      and verify `/api/history/status` before relying on saved history.
- [ ] Add pagination and search for long histories.
- [ ] Add a "new chat" button that calls `llm.reset()`.

### Packaging and deployment
- [ ] Re-validate `backend/build_exe.py`, `VisionQuest.spec`, and
      `backend/device.bat` after the move to the `backend/` package.
- [ ] Verify `Render` (`render.yaml`) and `Vercel` (`frontend/.env.local`):
      `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_WS_URL`, and
      `VISIONQUEST_CORS_ORIGINS` must all match the deployed origins.
- [ ] Add a CI workflow for `npm --prefix frontend run typecheck`,
      `npm --prefix frontend run build`, and Python import checks.

### Testing
- [ ] There is no automated test suite. Add pytest coverage for command
      matching, chat fallbacks, and the API routes.
- [ ] Add a smoke test that runs without `XAI_API_KEY` and asserts the graceful
      fallback.
- [ ] Add a live (opt-in) test that checks the configured Grok key and model.

### UI polish
- [ ] Verify the side chat toggle on mobile and narrow windows.
- [ ] Add streaming replies so long answers appear as they are generated.
- [ ] Add an error banner when the backend WebSocket disconnects.
- [ ] Consider Hinglish/multilingual replies; the system prompt is English today.
- [ ] Add keyboard shortcuts for opening/closing the chat panel and stopping
      speech.

## Quick commands

```powershell
# Backend + built UI (single process)
npm --prefix frontend run build
python -m backend.main

# Two-terminal development
python -m backend.main
cd frontend; npm run dev

# Checks
npm --prefix frontend run typecheck
npm --prefix frontend run build
python -m compileall backend
```
