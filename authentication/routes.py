import asyncio
import secrets

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, Field, SecretStr

from authentication.password import (
    hash_password,
    verify_password
)

from authentication.users import (
    get_user_by_email,
    update_last_login
)

from authentication.jwt_handler import (
    create_access_token,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

from authentication.dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


DUMMY_HASH = hash_password(
    secrets.token_urlsafe(32)
)


class LoginRequest(BaseModel):

    email: str = Field(
        min_length=3,
        max_length=254
    )

    password: SecretStr


class LoginResponse(BaseModel):

    access_token: str
    token_type: str
    expires_in: int


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest):

    user = await get_user_by_email(
        request.email
    )

    stored_hash = (
        user["password_hash"]
        if user
        else DUMMY_HASH
    )

    valid_password = await asyncio.to_thread(
        verify_password,
        request.password.get_secret_value(),
        stored_hash
    )

    if (
        user is None
        or not valid_password
        or not user["is_active"]
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    token = create_access_token(
        user["user_id"]
    )

    await update_last_login(
        user["user_id"]
    )

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.get("/me")
async def get_profile(
    user: dict = Depends(get_current_user)
):

    return user