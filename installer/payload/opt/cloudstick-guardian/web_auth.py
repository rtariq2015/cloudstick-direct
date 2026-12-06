
import base64
import hashlib
import hmac
import json
import time
import os
import stat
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
    check = getattr(handler, "_check", lambda: None)
    expiry = getattr(handler, "deadline_exception", ())
    check()

    headers = handler.headers.get_all("Authorization", [])
    header = headers[0] if len(headers) == 1 else ""
    # Bound work before encoding, hashing or decoding attacker-controlled text.
    if not isinstance(header, str) or len(header) > 2048:
        header = "invalid"

    try:
        check()
        fd = os.open(CREDENTIALS, os.O_RDONLY | os.O_NONBLOCK)
        try:
            source = os.fdopen(fd, "rb", buffering=0)
        except (OSError, ValueError):
            os.close(fd)
            raise
        with source:
            check()
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ValueError("Credentials must be a regular file")
            config_bytes = source.read(16385)
            check()
            if len(config_bytes) > 16384:
                raise ValueError("Credentials exceed processing limit")
        config_key = hashlib.sha256(config_bytes).digest()
        check()
    except (OSError, ValueError):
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
        check()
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
        check()

        if (not isinstance(config, dict) or
                type(config.get("iterations")) is not int or config["iterations"] != 600000 or
                not isinstance(config.get("username"), str) or len(config["username"]) > 2048 or
                not isinstance(config.get("salt"), str) or not 2 <= len(config["salt"]) <= 128 or
                len(config["salt"]) % 2 or
                any(c not in "0123456789abcdefABCDEF" for c in config["salt"]) or
                not isinstance(config.get("password_hash"), str) or len(config["password_hash"]) != 64 or
                any(c not in "0123456789abcdefABCDEF" for c in config["password_hash"])):
            raise ValueError("Invalid credentials configuration")

        valid = False

        if header.startswith("Basic ") and len(header) <= 2048:
            raw = base64.b64decode(
                header[6:], validate=True
            ).decode("utf-8")

            username, password = raw.split(":", 1)

            check()
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode(),
                bytes.fromhex(config["salt"]),
                config["iterations"]
            )
            check()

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
            until = time.monotonic() + 300
            check()
            failures = 0
            verified_key = key
            verified_config = config_key
            verified_until = until
            return True

    except Exception as exc:
        if isinstance(exc, expiry):
            raise
        valid = False

    check()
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
