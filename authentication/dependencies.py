import jwt
from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)
from authentication.jwt_handler import verify_access_token
from authentication.users import get_user_access


security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(security)
):
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired access token.",
        headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise unauthorized
    try:
        user_id = verify_access_token(
            credentials.credentials
        )
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized
    user = await get_user_access(user_id)
    if user is None or not user["is_active"]:
        raise unauthorized
    return user


async def require_chat_permission(
    user: dict = Depends(get_current_user)
):

    if "chat.use" not in user["permissions"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to use the chatbot."
        )
    return user