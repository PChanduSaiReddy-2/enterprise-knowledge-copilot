from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError
)


hasher = PasswordHasher()


def hash_password(password: str) -> str:

    if len(password) < 15:
        raise ValueError(
            "Password must contain at least 15 characters."
        )

    return hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str
) -> bool:

    try:

        return hasher.verify(
            password_hash,
            password
        )

    except (InvalidHashError, VerificationError):

        return False