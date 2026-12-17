"""Supabase JWT verifier tests."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from app.core.auth import (
    SupabaseJWTVerifier,
    TokenVerificationError,
    TokenVerificationUnavailable,
)


def _public_jwk(public_key: Any, *, kid: str, alg: str) -> dict[str, Any]:
    if alg == "ES256":
        jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(public_key))
    else:
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
    jwk.update({"kid": kid, "alg": alg, "use": "sig"})
    return jwk


def _jwk_set(*keys: dict[str, Any]) -> dict[str, Any]:
    return {"keys": list(keys)}


async def test_hs256_token_verification_returns_user_id(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
) -> None:
    user_id = uuid.uuid4()
    verifier = SupabaseJWTVerifier(
        supabase_url=supabase_url,
        jwt_secret=jwt_secret,
    )
    token = make_access_token(subject=user_id)

    assert await verifier.verify(token) == user_id


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 10},
        {"aud": "anon"},
        {"iss": "https://evil.example/auth/v1"},
        {"sub": None},
        {"sub": "not-a-uuid"},
        {"role": "service_role", "sub": None},
    ],
)
async def test_hs256_rejects_invalid_claims(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
    overrides: dict[str, object],
) -> None:
    verifier = SupabaseJWTVerifier(
        supabase_url=supabase_url,
        jwt_secret=jwt_secret,
    )
    token = make_access_token(**overrides)

    with pytest.raises(TokenVerificationError):
        await verifier.verify(token)


async def test_hs256_rejects_wrong_secret(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
) -> None:
    verifier = SupabaseJWTVerifier(
        supabase_url=supabase_url,
        jwt_secret=jwt_secret,
    )
    token = make_access_token(secret="a-different-secret-that-is-long-enough")

    with pytest.raises(TokenVerificationError):
        await verifier.verify(token)


async def test_hs256_rejected_when_secret_not_configured(
    supabase_url: str,
    make_access_token: Callable[..., str],
) -> None:
    verifier = SupabaseJWTVerifier(supabase_url=supabase_url, jwt_secret=None)
    token = make_access_token()

    with pytest.raises(TokenVerificationError):
        await verifier.verify(token)


async def test_verifier_requires_supabase_url(jwt_secret: str) -> None:
    verifier = SupabaseJWTVerifier(supabase_url=None, jwt_secret=jwt_secret)

    with pytest.raises(TokenVerificationUnavailable):
        await verifier.verify("header.payload.signature")


@pytest.mark.parametrize("algorithm", ["HS384", "none"])
async def test_unsupported_algorithms_are_rejected(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
    algorithm: str,
) -> None:
    verifier = SupabaseJWTVerifier(supabase_url=supabase_url, jwt_secret=jwt_secret)
    if algorithm == "none":
        token = jwt.encode(
            {
                "iss": f"{supabase_url}/auth/v1",
                "aud": "authenticated",
                "sub": str(uuid.uuid4()),
                "exp": int(time.time()) + 60,
            },
            key="",
            algorithm="none",
        )
    else:
        token = make_access_token(secret=jwt_secret * 2, algorithm=algorithm)

    with pytest.raises(TokenVerificationError):
        await verifier.verify(token)


@pytest.mark.parametrize("algorithm", ["ES256", "RS256"])
async def test_asymmetric_jwks_token_verification_and_cache(
    supabase_url: str,
    algorithm: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if algorithm == "ES256":
        private_key = ec.generate_private_key(ec.SECP256R1())
    else:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    kid = f"{algorithm.lower()}-key-1"
    jwk = _public_jwk(private_key.public_key(), kid=kid, alg=algorithm)
    verifier = SupabaseJWTVerifier(supabase_url=supabase_url, jwt_secret=None)
    fetch_count = 0

    async def fake_fetch() -> dict[str, Any]:
        nonlocal fetch_count
        fetch_count += 1
        return _jwk_set(jwk)

    monkeypatch.setattr(verifier, "_fetch_jwks", fake_fetch)

    user_id = uuid.uuid4()
    now = int(time.time())
    token = jwt.encode(
        {
            "iss": f"{supabase_url}/auth/v1",
            "aud": "authenticated",
            "sub": str(user_id),
            "exp": now + 3600,
        },
        private_key,
        algorithm=algorithm,
        headers={"kid": kid},
    )

    assert await verifier.verify(token) == user_id
    assert await verifier.verify(token) == user_id
    assert fetch_count == 1


async def test_unknown_kid_refreshes_jwks_when_cooldown_allows(
    supabase_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_key = ec.generate_private_key(ec.SECP256R1())
    second_key = ec.generate_private_key(ec.SECP256R1())
    first_jwk = _public_jwk(first_key.public_key(), kid="key-1", alg="ES256")
    second_jwk = _public_jwk(second_key.public_key(), kid="key-2", alg="ES256")
    responses = [_jwk_set(first_jwk), _jwk_set(second_jwk)]
    calls = 0

    async def fake_fetch() -> dict[str, Any]:
        nonlocal calls
        response = responses[min(calls, len(responses) - 1)]
        calls += 1
        return response

    verifier = SupabaseJWTVerifier(
        supabase_url=supabase_url,
        jwt_secret=None,
        jwks_refresh_cooldown=0.0,
    )
    monkeypatch.setattr(verifier, "_fetch_jwks", fake_fetch)

    now = int(time.time())
    claims = {
        "iss": f"{supabase_url}/auth/v1",
        "aud": "authenticated",
        "sub": str(uuid.uuid4()),
        "exp": now + 3600,
    }
    first_token = jwt.encode(
        claims,
        first_key,
        algorithm="ES256",
        headers={"kid": "key-1"},
    )
    second_token = jwt.encode(
        claims,
        second_key,
        algorithm="ES256",
        headers={"kid": "key-2"},
    )

    assert await verifier.verify(first_token)
    assert await verifier.verify(second_token)
    assert calls == 2


async def test_unknown_kid_is_rejected(
    supabase_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk = _public_jwk(private_key.public_key(), kid="known-key", alg="ES256")

    async def fake_fetch() -> dict[str, Any]:
        return _jwk_set(jwk)

    verifier = SupabaseJWTVerifier(
        supabase_url=supabase_url,
        jwt_secret=None,
        jwks_refresh_cooldown=0.0,
    )
    monkeypatch.setattr(verifier, "_fetch_jwks", fake_fetch)
    token = jwt.encode(
        {
            "iss": f"{supabase_url}/auth/v1",
            "aud": "authenticated",
            "sub": str(uuid.uuid4()),
            "exp": int(time.time()) + 3600,
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "other-key"},
    )

    with pytest.raises(TokenVerificationError):
        await verifier.verify(token)


def _unsigned_shape_token(*, header: dict[str, Any]) -> str:
    """Build a structurally valid JWT whose signature is never verified."""

    def encode(value: bytes) -> str:
        return jwt.utils.base64url_encode(value).decode()

    def segment(value: dict[str, Any]) -> str:
        return encode(json.dumps(value).encode())

    return f"{segment(header)}.{segment({'sub': str(uuid.uuid4())})}.{encode(b'sig')}"


async def test_jwks_fetch_failure_raises_unavailable(
    supabase_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verifier = SupabaseJWTVerifier(supabase_url=supabase_url, jwt_secret=None)

    async def failing_fetch() -> dict[str, Any]:
        request = httpx.Request("GET", "http://auth.test/jwks")
        raise httpx.ConnectError("network down", request=request)

    monkeypatch.setattr(verifier, "_fetch_jwks", failing_fetch)
    token = _unsigned_shape_token(header={"alg": "ES256", "kid": "some-key"})

    with pytest.raises(TokenVerificationUnavailable):
        await verifier.verify(token)


@pytest.mark.parametrize(
    "jwks",
    [
        {"keys": []},
        {"keys": [{"kty": "oct", "kid": "symmetric"}]},
        {"nope": []},
    ],
)
async def test_invalid_jwks_raises_unavailable(
    supabase_url: str,
    monkeypatch: pytest.MonkeyPatch,
    jwks: dict[str, Any],
) -> None:
    verifier = SupabaseJWTVerifier(supabase_url=supabase_url, jwt_secret=None)

    async def fake_fetch() -> dict[str, Any]:
        return jwks

    monkeypatch.setattr(verifier, "_fetch_jwks", fake_fetch)
    token = _unsigned_shape_token(header={"alg": "ES256", "kid": "some-key"})

    with pytest.raises(TokenVerificationUnavailable):
        await verifier.verify(token)
