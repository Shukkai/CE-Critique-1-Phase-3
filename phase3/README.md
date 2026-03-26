# Phase 3 – Simplified Hardware Login (WebAuthn Passkey)

## Overview

This phase implements passwordless authentication using the **WebAuthn / FIDO2** standard. Users register a passkey on their device and log in by signing a server-issued challenge — no passwords involved.

## Architecture

- **Backend**: FastAPI + `py_webauthn` (webauthn==2.7.1)
- **Frontend**: Vanilla HTML/JS using the `navigator.credentials` API
- **Storage**: In-memory (resets on server restart)

## How to Run

```bash
# From the project root directory
docker compose up --build -d
docker compose exec app uvicorn phase3.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Then open **http://localhost:8000** in Chrome or Edge.

> **Important**: WebAuthn requires `localhost` or HTTPS. Do not access via IP address (e.g. `127.0.0.1`).

## File Structure

```
phase3/
├── __init__.py
├── ph3_requirements.txt
└── app/
    ├── __init__.py
    ├── main.py              # FastAPI endpoints
    ├── static/              # (empty, reserved)
    └── templates/
        └── index.html       # Frontend UI + WebAuthn JS
```

## API Endpoints

| Method | Path                 | Description                              |
|--------|----------------------|------------------------------------------|
| GET    | `/`                  | Serves the login/register HTML page      |
| POST   | `/register/begin`    | Generates WebAuthn registration options  |
| POST   | `/register/complete` | Verifies attestation, stores credential  |
| POST   | `/login/begin`       | Generates authentication challenge       |
| POST   | `/login/complete`    | Verifies signature against stored pubkey |

## Features & Grading Checklist

### Registration (15 pts)
1. User enters a username and clicks **Register**.
2. Server generates a challenge and registration options.
3. Browser prompts the user to create and save a passkey via `navigator.credentials.create()`.
4. Server verifies the attestation response and stores the user's public key and credential ID.

### Login (15 pts)
1. User enters their username and clicks **Login**.
2. Server sends a random challenge with the user's allowed credential.
3. Browser prompts the user to authenticate via `navigator.credentials.get()`, which signs the challenge.
4. Server verifies the signature using the stored public key.

### Error Handling (10 pts)
| Scenario                                  | Result                                                            |
|-------------------------------------------|-------------------------------------------------------------------|
| Register with an already registered name  | `409` — "Username 'xxx' is already registered."                   |
| Login with an unregistered name           | `404` — "Username 'xxx' is not registered."                       |
| Cancel the passkey prompt on registration | Client-side catch — "Registration cancelled — the 'save private key' process was dismissed." |
| Cancel the passkey prompt on login        | Client-side catch — "Login cancelled — the authentication process was dismissed."            |

## Dependencies

All dependencies are included in the root `requirements.txt`. No additional packages are required for Phase 3.

Key libraries used:
- `webauthn==2.7.1` — WebAuthn registration/authentication option generation and response verification
- `fastapi==0.95.2` — Web framework
- `jinja2==3.1.6` — HTML templating