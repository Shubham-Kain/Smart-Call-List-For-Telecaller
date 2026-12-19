import hmac
import secrets
from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from app.config import get_settings


def _get_serializer() -> URLSafeTimedSerializer:
    settings = get_settings()
    return URLSafeTimedSerializer(settings.SESSION_SECRET, salt="finequs-session-v1")


def verify_pin(submitted_pin: str) -> bool:
    """Constant-time PIN comparison against configured APP_PIN."""
    settings = get_settings()
    expected = settings.APP_PIN
    if not expected or not submitted_pin:
        return False
    return hmac.compare_digest(submitted_pin.encode("utf-8"), expected.encode("utf-8"))


def create_session_token() -> str:
    """Create a signed session token."""
    serializer = _get_serializer()
    return serializer.dumps({"role": "telecaller", "nonce": secrets.token_hex(16)})


def verify_session_token(token: str | None) -> dict | None:
    """Validate signed session token and return payload if valid."""
    if not token:
        return None
    settings = get_settings()
    serializer = _get_serializer()
    try:
        data = serializer.loads(token, max_age=settings.SESSION_MAX_AGE)
        if isinstance(data, dict) and data.get("role") == "telecaller":
            return data
    except (BadSignature, SignatureExpired):
        return None
    return None


def set_auth_cookies(response: Response) -> str:
    """Set HttpOnly session cookie and CSRF cookie on response. Returns CSRF token."""
    settings = get_settings()
    session_token = create_session_token()
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.SESSION_MAX_AGE,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # Readable by frontend JS to send in X-CSRF-Token header
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.SESSION_MAX_AGE,
        path="/",
    )
    return csrf_token


def clear_auth_cookies(response: Response) -> None:
    """Clear session and CSRF cookies."""
    settings = get_settings()
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")


def get_current_session(request: Request) -> dict:
    """FastAPI dependency that enforces authenticated telecaller session."""
    settings = get_settings()
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session_data = verify_session_token(token)
    if not session_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in with your PIN.",
        )
    return session_data


def verify_csrf(request: Request) -> None:
    """FastAPI dependency that enforces double-submit CSRF token on state-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    settings = get_settings()
    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_token = request.headers.get("X-CSRF-Token")
    if (
        not cookie_token
        or not header_token
        or not hmac.compare_digest(cookie_token.encode("utf-8"), header_token.encode("utf-8"))
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )
