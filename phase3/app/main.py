"""
Phase 3 – Simplified Hardware Login (WebAuthn / Passkey)
Asymmetric 2FA using the WebAuthn standard.

Endpoints:
  GET  /                    → serves the HTML UI
  POST /register/begin      → generate registration options
  POST /register/complete   → verify attestation & store credential
  POST /login/begin         → generate authentication options
  POST /login/complete      → verify assertion signature
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import json
import base64

from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
    options_to_json,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
    PublicKeyCredentialDescriptor,
)
from webauthn.helpers import bytes_to_base64url, base64url_to_bytes

# ---------------------------------------------------------------------------
# App & config
# ---------------------------------------------------------------------------

app = FastAPI(title="Phase 3 – WebAuthn Passkey")

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Relying Party configuration – must match the origin the browser sees.
RP_ID = "localhost"
RP_NAME = "Crypto‑Eng Phase 3"
ORIGIN = "http://localhost:8000"

# ---------------------------------------------------------------------------
# In‑memory stores (sufficient for this coursework)
# ---------------------------------------------------------------------------

# username → { "credential_id": bytes, "public_key": bytes, "sign_count": int }
USER_CREDENTIALS: dict[str, dict] = {}

# username → current challenge bytes (ephemeral, one per flow)
CURRENT_CHALLENGES: dict[str, bytes] = {}

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ── Registration ──────────────────────────────────────────────────────────

@app.post("/register/begin")
async def register_begin(request: Request):
    body = await request.json()
    username = body.get("username", "").strip()

    if not username:
        return JSONResponse({"error": "Username cannot be empty."}, status_code=400)

    if username in USER_CREDENTIALS:
        return JSONResponse(
            {"error": f"Username '{username}' is already registered."},
            status_code=409,
        )

    options = generate_registration_options(
        rp_id=RP_ID,
        rp_name=RP_NAME,
        user_id=username.encode("utf-8"),
        user_name=username,
        user_display_name=username,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.DISCOURAGED,
        ),
    )

    # Persist challenge so we can verify it in /register/complete
    CURRENT_CHALLENGES[username] = options.challenge

    return JSONResponse(json.loads(options_to_json(options)))


@app.post("/register/complete")
async def register_complete(request: Request):
    body = await request.json()
    username = body.get("username", "").strip()

    if username not in CURRENT_CHALLENGES:
        return JSONResponse({"error": "No registration in progress for this user."}, status_code=400)

    try:
        credential = body.get("credential")

        verification = verify_registration_response(
            credential=credential,
            expected_challenge=CURRENT_CHALLENGES[username],
            expected_rp_id=RP_ID,
            expected_origin=ORIGIN,
        )

        # Store the credential
        USER_CREDENTIALS[username] = {
            "credential_id": verification.credential_id,
            "public_key": verification.credential_public_key,
            "sign_count": verification.sign_count,
            "login_count": 0,
        }

        del CURRENT_CHALLENGES[username]

        return JSONResponse({
            "success": True,
            "message": f"User '{username}' registered successfully!",
            "credential_id": bytes_to_base64url(verification.credential_id),
            "public_key": bytes_to_base64url(verification.credential_public_key),
        })

    except Exception as e:
        del CURRENT_CHALLENGES[username]
        return JSONResponse({"error": str(e)}, status_code=400)


# ── Authentication ────────────────────────────────────────────────────────

@app.post("/login/begin")
async def login_begin(request: Request):
    body = await request.json()
    username = body.get("username", "").strip()

    if not username:
        return JSONResponse({"error": "Username cannot be empty."}, status_code=400)

    if username not in USER_CREDENTIALS:
        return JSONResponse(
            {"error": f"Username '{username}' is not registered."},
            status_code=404,
        )

    user_cred = USER_CREDENTIALS[username]

    options = generate_authentication_options(
        rp_id=RP_ID,
        allow_credentials=[
            PublicKeyCredentialDescriptor(id=user_cred["credential_id"]),
        ],
        user_verification=UserVerificationRequirement.DISCOURAGED,
    )

    CURRENT_CHALLENGES[username] = options.challenge

    return JSONResponse(json.loads(options_to_json(options)))


@app.post("/login/complete")
async def login_complete(request: Request):
    body = await request.json()
    username = body.get("username", "").strip()

    if username not in CURRENT_CHALLENGES:
        return JSONResponse({"error": "No login in progress for this user."}, status_code=400)

    user_cred = USER_CREDENTIALS.get(username)
    if not user_cred:
        return JSONResponse({"error": "User not found."}, status_code=404)

    try:
        credential = body.get("credential")

        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=CURRENT_CHALLENGES[username],
            expected_rp_id=RP_ID,
            expected_origin=ORIGIN,
            credential_public_key=user_cred["public_key"],
            credential_current_sign_count=user_cred["sign_count"],
        )

        # Update sign count
        USER_CREDENTIALS[username]["sign_count"] = verification.new_sign_count
        USER_CREDENTIALS[username]["login_count"] = user_cred.get("login_count", 0) + 1

        del CURRENT_CHALLENGES[username]

        return JSONResponse({
            "success": True,
            "message": f"Welcome back, {username}!",
            "credential_id": bytes_to_base64url(user_cred["credential_id"]),
            "public_key": bytes_to_base64url(user_cred["public_key"]),
            "sign_count": verification.new_sign_count,
            "login_count": USER_CREDENTIALS[username]["login_count"],
        })

    except Exception as e:
        del CURRENT_CHALLENGES[username]
        return JSONResponse({"error": str(e)}, status_code=400)