import hashlib
import hmac
import json
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, NoReturn
from urllib.parse import parse_qsl, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from itam.config import settings
from itam.db import get_db
from itam.models import AuthReplay, AuthSession, RateLimitBucket, User

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)
DB = Annotated[Session, Depends(get_db, scope="function")]


def utcnow() -> datetime:
    return datetime.now(UTC)


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def fail(status: int, code: str, message: str) -> NoReturn:
    raise HTTPException(status, detail={"code": code, "message": message})


class TelegramIdentity(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    id: int = Field(gt=0, le=2**63 - 1)
    first_name: str = Field(min_length=1, max_length=128)
    username: str | None = Field(default=None, max_length=64)
    photo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("photo_url")
    @classmethod
    def safe_photo_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(ord(char) <= 32 or ord(char) == 127 or char == "\\" for char in value):
            raise ValueError("Photo URL must be a safe HTTPS URL")
        raw = urlsplit(value)
        if raw.scheme != "https" or not raw.netloc or not raw.hostname:
            raise ValueError("Photo URL must contain an explicit HTTPS authority")
        parsed = TypeAdapter(HttpUrl).validate_python(value)
        if parsed.scheme != "https" or parsed.username is not None or parsed.password is not None:
            raise ValueError("Photo URL must use HTTPS without credentials")
        return value


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    init_data: str = Field(min_length=1, max_length=16384)


class TokenOutput(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


def validate_init_data(raw: str, now: datetime | None = None) -> TelegramIdentity:
    now = now or utcnow()
    try:
        pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=40)
        fields = dict(pairs)
        if len(pairs) != len(fields):
            raise ValueError("duplicate keys")
        digest = fields.pop("hash")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            raise ValueError("invalid digest")
        bot_token = settings.bot_token.get_secret_value()
        if not bot_token:
            fail(503, "auth_unconfigured", "Telegram authentication is not configured")
        secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, digest.lower()):
            raise ValueError("invalid signature")
        timestamp = int(fields["auth_date"])
        age = now.timestamp() - timestamp
        if age < -30 or age > settings.init_data_ttl_seconds:
            raise ValueError("expired or future initData")
        return TelegramIdentity.model_validate(json.loads(fields["user"]))
    except (ValueError, KeyError, TypeError, ValidationError):
        fail(401, "invalid_init_data", "Invalid or expired Telegram initData")
    raise AssertionError("unreachable")


def rate_limit(db: Session, identity: str, category: str, limit: int) -> None:
    now = utcnow()
    bucket = int(now.timestamp()) // 60
    key = hash_token(f"{category}:{identity}:{bucket}")
    # Expired buckets contain only digests, never raw IPs or Telegram data.
    db.execute(delete(RateLimitBucket).where(RateLimitBucket.expires_at < now))
    statement = insert(RateLimitBucket).values(
        key=key, count=1, expires_at=now + timedelta(minutes=2)
    )
    count = db.scalar(
        statement.on_conflict_do_update(
            index_elements=[RateLimitBucket.key],
            set_={"count": RateLimitBucket.count + 1},
        ).returning(RateLimitBucket.count)
    )
    # Commit the attempt even if the request later fails. This must use a separate
    # short transaction from the business transaction (see rate_limit_request).
    if count is not None and count > limit:
        fail(429, "rate_limited", "Too many requests; retry in one minute")


def rate_limit_request(identity: str, category: str, limit: int) -> None:
    from itam.db import LimiterSessionLocal

    exceeded = False
    with LimiterSessionLocal.begin() as limiter_db:
        try:
            rate_limit(limiter_db, identity, category, limit)
        except HTTPException as exc:
            if exc.status_code != 429:
                raise
            exceeded = True
    if exceeded:
        fail(429, "rate_limited", "Too many requests; retry in one minute")


def current_user(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        fail(401, "unauthorized", "A valid bearer session is required")
    raw = credentials.credentials
    if len(raw) > 256:
        fail(401, "unauthorized", "Invalid session")
    session = db.get(AuthSession, hash_token(raw))
    if session is None or session.revoked or session.expires_at <= utcnow():
        fail(401, "unauthorized", "Invalid or expired session")
    user = db.get(User, session.user_id)
    if user is None:
        fail(401, "unauthorized", "Invalid session")
    return user


def organizer(user: Annotated[User, Depends(current_user)]) -> User:
    if user.telegram_id not in settings.admin_telegram_ids:
        fail(403, "forbidden", "Organizer access required")
    return user


@router.post("/telegram", response_model=TokenOutput)
def login(data: LoginInput, request: Request, response: Response, db: DB):
    rate_limit_request(
        request.client.host if request.client else "unknown",
        "auth",
        settings.auth_requests_per_minute,
    )
    identity = validate_init_data(data.init_data)
    now = utcnow()
    # Canonical signature is stable even if an attacker reorders query parameters.
    fingerprint = dict(parse_qsl(data.init_data))["hash"].lower()
    db.execute(delete(AuthReplay).where(AuthReplay.expires_at < now))
    accepted = db.scalar(
        insert(AuthReplay)
        .values(
            fingerprint=fingerprint,
            expires_at=now + timedelta(seconds=settings.init_data_ttl_seconds + 60),
        )
        .on_conflict_do_nothing()
        .returning(AuthReplay.fingerprint)
    )
    if accepted is None:
        fail(409, "init_data_replayed", "Reopen the Mini App to obtain fresh initData")
    statement = insert(User).values(
        telegram_id=identity.id,
        first_name=identity.first_name,
        username=identity.username,
        photo_url=identity.photo_url,
    )
    user_id = db.scalar(
        statement.on_conflict_do_update(
            index_elements=[User.telegram_id],
            set_={
                "first_name": identity.first_name,
                "username": identity.username,
                "photo_url": identity.photo_url,
            },
        ).returning(User.id)
    )
    token = secrets.token_urlsafe(32)
    expiry = now + timedelta(seconds=settings.session_ttl_seconds)
    db.add(AuthSession(token_hash=hash_token(token), user_id=user_id, expires_at=expiry))
    db.flush()
    response.headers["Cache-Control"] = "no-store"
    return TokenOutput(access_token=token, expires_at=expiry)


@router.delete("/session", status_code=204)
def logout(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    user: Annotated[User, Depends(current_user)],
):
    assert credentials is not None
    session = db.get(AuthSession, hash_token(credentials.credentials))
    assert session is not None
    session.revoked = True
