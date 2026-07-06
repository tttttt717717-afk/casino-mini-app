import hashlib
import hmac
import json
import time
import urllib.parse


class InvalidInitData(Exception):
    pass


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int = 86400) -> dict:
    """Validate Telegram WebApp initData per Telegram docs and return parsed fields
    (including decoded 'user' dict). Raises InvalidInitData if invalid or expired."""
    if not init_data:
        raise InvalidInitData("empty init_data")

    pairs = urllib.parse.parse_qsl(init_data, strict_parsing=False)
    data = dict(pairs)
    received_hash = data.pop("hash", None)
    if not received_hash:
        raise InvalidInitData("missing hash")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        raise InvalidInitData("hash mismatch")

    auth_date = data.get("auth_date")
    if auth_date is not None:
        if time.time() - int(auth_date) > max_age_seconds:
            raise InvalidInitData("init_data expired")

    if "user" in data:
        data["user"] = json.loads(data["user"])

    return data
