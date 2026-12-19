from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from app.config import get_settings
from app.security import (
    clear_auth_cookies,
    set_auth_cookies,
    verify_csrf,
    verify_pin,
    verify_session_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    pin: str = Field(..., min_length=1, max_length=32)


@router.post("/login")
def login(payload: LoginRequest, response: Response):
    if not verify_pin(payload.pin.strip()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid PIN. Please try again.",
        )
    csrf_token = set_auth_cookies(response)
    return {
        "authenticated": True,
        "user": "Telecaller",
        "csrf_token": csrf_token,
    }


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(response: Response):
    clear_auth_cookies(response)
    return {"authenticated": False, "message": "Signed out successfully."}


@router.get("/session")
def get_session(request: Request):
    settings = get_settings()
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session_data = verify_session_token(token)
    if not session_data:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": "Telecaller"}
