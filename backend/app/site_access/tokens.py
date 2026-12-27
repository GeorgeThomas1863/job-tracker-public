import hashlib
import hmac
import secrets
import time
from datetime import timedelta

ACCESS_LIFETIME = timedelta(hours=24)
# Random at every start, so nobody can test password guesses by forging cookies.
SIGNING_KEY = secrets.token_bytes(32)


def create_access_token() -> str:
    expires_at = str(int(time.time() + ACCESS_LIFETIME.total_seconds()))
    return f"{expires_at}.{sign(expires_at)}"


def is_valid_access_token(token: str) -> bool:
    expires_at, _, signature = token.partition(".")
    is_genuine = hmac.compare_digest(signature.encode(), sign(expires_at).encode())
    return is_genuine and int(expires_at) > time.time()


def sign(text: str) -> str:
    return hmac.new(SIGNING_KEY, text.encode(), hashlib.sha256).hexdigest()
