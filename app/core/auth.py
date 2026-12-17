"""Supabase JWT verification using JWKS (with optional legacy HS256 fallback)."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Any

import httpx
import jwt

logger = logging.getLogger("app.auth")

_ASYMMETRIC_ALGORITHMS = frozenset({"ES256", "RS256"})
_LEGACY_ALGORITHM = "HS256"
_SUPPORTED_JWK_KEY_TYPES = frozenset({"EC", "RSA"})


class TokenVerificationError(Exception):
    """The bearer token is missing required claims or failed verification."""


class TokenVerificationUnavailable(Exception):
    """Signing keys or verifier configuration are unavailable."""


class SupabaseJWTVerifier:
    """Verify Supabase Auth access tokens.

    Asymmetric tokens (ES256/RS256) are verified against the project's public
    JWKS endpoint, cached in memory and refreshed when the cache expires or an
    unknown key id appears. Legacy HS256 tokens are accepted only when
    ``jwt_secret`` is explicitly configured (useful for local Supabase or
    legacy projects).
    """

    def __init__(
        self,
        *,
        supabase_url: str | None,
        jwt_secret: str | None = None,
        audience: str = "authenticated",
        jwks_cache_ttl: float = 600.0,
        jwks_refresh_cooldown: float = 10.0,
        http_timeout: float = 5.0,
    ) -> None:
        base_url = supabase_url.rstrip("/") if supabase_url else None
        self._issuer = f"{base_url}/auth/v1" if base_url else None
        self._jwks_url = f"{base_url}/auth/v1/.well-known/jwks.json" if base_url else None
        self._jwt_secret = jwt_secret
        self._audience = audience
        self._jwks_cache_ttl = jwks_cache_ttl
        self._jwks_refresh_cooldown = jwks_refresh_cooldown
        self._http_timeout = http_timeout
        self._keys: dict[str, jwt.PyJWK] = {}
        self._keys_fetched_at: float | None = None
        self._last_refresh_attempt_at: float | None = None
        self._lock = asyncio.Lock()

    async def verify(self, token: str) -> uuid.UUID:
        """Validate a Supabase access token and return its user id."""

        if not token or token.count(".") != 2:
            raise TokenVerificationError("Malformed token.")
        if not self._issuer:
            raise TokenVerificationUnavailable("SUPABASE_URL is not configured.")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise TokenVerificationError("Malformed token header.") from exc

        algorithm = header.get("alg")
        if not isinstance(algorithm, str):
            raise TokenVerificationError("Missing token algorithm.")

        if algorithm == _LEGACY_ALGORITHM:
            if not self._jwt_secret:
                raise TokenVerificationError("Unsupported token algorithm.")
            key: Any = self._jwt_secret
        elif algorithm in _ASYMMETRIC_ALGORITHMS:
            key_id = header.get("kid")
            if not isinstance(key_id, str) or not key_id:
                raise TokenVerificationError("Missing token key id.")
            key = await self._get_verification_key(key_id)
        else:
            raise TokenVerificationError("Unsupported token algorithm.")

        try:
            payload = jwt.decode(
                token,
                key,
                algorithms=[algorithm],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "sub"]},
            )
        except jwt.InvalidTokenError as exc:
            raise TokenVerificationError("Token verification failed.") from exc

        subject = payload.get("sub")
        if not isinstance(subject, str):
            raise TokenVerificationError("Token subject is missing.")
        try:
            return uuid.UUID(subject)
        except ValueError as exc:
            raise TokenVerificationError("Token subject is not a UUID.") from exc

    async def _get_verification_key(self, key_id: str) -> Any:
        keys = await self._get_keys()
        jwk = keys.get(key_id)
        if jwk is None:
            keys = await self._get_keys(force_refresh=True)
            jwk = keys.get(key_id)
        if jwk is None:
            raise TokenVerificationError("Unknown token signing key.")
        return jwk.key

    async def _get_keys(self, *, force_refresh: bool = False) -> dict[str, jwt.PyJWK]:
        now = time.monotonic()
        if (
            not force_refresh
            and self._keys
            and self._keys_fetched_at is not None
            and now - self._keys_fetched_at < self._jwks_cache_ttl
        ):
            return self._keys

        async with self._lock:
            now = time.monotonic()
            if (
                not force_refresh
                and self._keys
                and self._keys_fetched_at is not None
                and now - self._keys_fetched_at < self._jwks_cache_ttl
            ):
                return self._keys

            if (
                force_refresh
                and self._keys_fetched_at is not None
                and self._last_refresh_attempt_at is not None
                and now - self._last_refresh_attempt_at < self._jwks_refresh_cooldown
            ):
                return self._keys

            self._last_refresh_attempt_at = now
            try:
                data = await self._fetch_jwks()
                keys = self._parse_jwks(data)
            except (httpx.HTTPError, ValueError, KeyError, TypeError, jwt.PyJWTError) as exc:
                logger.warning(
                    "auth.jwks_unavailable",
                    extra={"error_type": type(exc).__name__},
                )
                raise TokenVerificationUnavailable("Unable to load Supabase signing keys.") from exc

            self._keys = keys
            self._keys_fetched_at = time.monotonic()
            return self._keys

    async def _fetch_jwks(self) -> dict[str, Any]:
        if not self._jwks_url:
            raise ValueError("JWKS URL is not configured.")
        async with httpx.AsyncClient(timeout=self._http_timeout) as client:
            response = await client.get(
                self._jwks_url,
                headers={"Accept": "application/json"},
            )
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict):
            raise ValueError("JWKS response is not an object.")
        return data

    @staticmethod
    def _parse_jwks(data: dict[str, Any]) -> dict[str, jwt.PyJWK]:
        raw_keys = data.get("keys")
        if not isinstance(raw_keys, list):
            raise ValueError("JWKS response is missing a keys array.")

        parsed: dict[str, jwt.PyJWK] = {}
        for entry in raw_keys:
            if not isinstance(entry, dict):
                continue
            kid = entry.get("kid")
            if not isinstance(kid, str) or not kid:
                continue
            if entry.get("kty") not in _SUPPORTED_JWK_KEY_TYPES:
                continue
            try:
                parsed[kid] = jwt.PyJWK.from_dict(entry)
            except (jwt.PyJWTError, ValueError, KeyError, TypeError):
                continue

        if not parsed:
            raise ValueError("JWKS response contains no usable public keys.")
        return parsed
