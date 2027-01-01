import os
import jwt

from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from uuid import UUID
load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
ISSUER = "bluepeak"
AUDIENCE = "copilot"

if not SECRET_KEY or len(SECRET_KEY.encode()) < 32:
    raise ValueError(
        "JWT_SECRET_KEY is missing or too short."
    )

def create_access_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
        "iss": ISSUER,
        "aud": AUDIENCE
    }
    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    return token


def verify_access_token(token: str) -> UUID:
    payload = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={
            "require": [
                "sub",
                "iat",
                "exp",
                "iss",
                "aud"
            ]
        }
    )
    return UUID(payload["sub"])