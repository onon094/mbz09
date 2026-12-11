"""Password/JWT technical primitives. No user model or role decisions."""

from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from shared.common.exception.errors import AuthenticationError
from shared.common.util.data import utc_now

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("Password must not be empty")
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


class TokenService:
    def __init__(self, settings):
        self.key = settings.jwt_secret_key.get_secret_value()
        self.algorithm = settings.jwt_algorithm
        self.minutes = settings.access_token_expire_minutes
        if len(self.key) < 32 or len(set(self.key)) < 12:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 strong characters")

    def issue(
        self, subject: str, *, claims: dict | None = None, expires_delta: timedelta | None = None
    ) -> str:
        if not subject:
            raise ValueError("Token subject required")
        claims = dict(claims or {})
        if set(claims) & {"sub", "exp", "iat", "nbf"}:
            raise ValueError("Reserved JWT claims cannot be overridden")
        now = utc_now()
        claims.update(
            sub=subject,
            iat=now,
            exp=now
            + (expires_delta if expires_delta is not None else timedelta(minutes=self.minutes)),
        )
        return jwt.encode(claims, self.key, algorithm=self.algorithm)

    def verify(self, token: str) -> dict:
        try:
            claims = jwt.decode(
                token,
                self.key,
                algorithms=[self.algorithm],
                options={"require": ["exp", "iat", "sub"]},
            )
            if not isinstance(claims["sub"], str) or not claims["sub"]:
                raise AuthenticationError()
            return claims
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise AuthenticationError() from exc
