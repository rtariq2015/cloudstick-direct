
import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

CREDENTIALS = Path("/etc/cloudstick-auth/credentials.json")

failures = 0
blocked_until = 0.0
verified_key = None
verified_until = 0.0
verified_config = None

def authorized(handler):
    global failures, blocked_until
    global verified_key, verified_until, verified_config

    handler.close_connection = True

    headers = handler.headers.get_all("Authorization", [])
    header = headers[0] if len(headers) == 1 else ""

    try:
        config_bytes = CREDENTIALS.read_bytes()
        config_key = hashlib.sha256(config_bytes).digest()
    except OSError:
        config_bytes = b""
        config_key = None

    key = hashlib.sha256(header.encode()).digest()

    if (
        header
        and config_key is not None
        and verified_config == config_key
        and verified_key is not None
        and hmac.compare_digest(key, verified_key)
        and time.monotonic() < verified_until
    ):
        return True

    if time.monotonic() < blocked_until:
        handler.send_response(429)
        handler.send_header("Retry-After", "30")
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return False


    try:
        config = json.loads(config_bytes)

        if config["iterations"] != 600000:
            raise ValueError("Invalid credentials configuration")

        valid = False

        if header.startswith("Basic ") and len(header) <= 2048:
            raw = base64.b64decode(
                header[6:], validate=True
            ).decode("utf-8")

            username, password = raw.split(":", 1)

            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode(),
                bytes.fromhex(config["salt"]),
                config["iterations"]
            )

            valid = (
                hmac.compare_digest(
                    username.encode(),
                    config["username"].encode()
                )
                and hmac.compare_digest(
                    digest.hex(),
                    config["password_hash"]
                )
            )

        if valid:
            failures = 0
            verified_key = key
            verified_config = config_key
            verified_until = time.monotonic() + 300
            return True

    except Exception:
        valid = False

    if header:
        failures += 1

        if failures >= 5:
            blocked_until = time.monotonic() + 30
            failures = 0

    handler.send_response(401)
    handler.send_header(
        "WWW-Authenticate",
        'Basic realm="CloudStick", charset="UTF-8"'
    )
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", "0")
    handler.end_headers()
    return False
