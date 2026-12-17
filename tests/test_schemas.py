"""Request schema validation tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.contact import ContactRequest
from app.schemas.profile import ProfileUpdateRequest


def test_contact_request_normalizes_text_and_optional_fields() -> None:
    payload = ContactRequest(
        name="  Asha Rao  ",
        email="  asha@example.com  ",
        phone="  +91 9999999999  ",
        subject="  Course details  ",
        message="  Please share the syllabus.  ",
    )

    assert payload.name == "Asha Rao"
    assert payload.email == "asha@example.com"
    assert payload.phone == "+91 9999999999"
    assert payload.subject == "Course details"
    assert payload.message == "Please share the syllabus."


def test_contact_request_turns_blank_optional_fields_into_none() -> None:
    payload = ContactRequest(
        name="Asha",
        email="asha@example.com",
        phone="   ",
        subject="",
        message="Hello",
    )

    assert payload.phone is None
    assert payload.subject is None


@pytest.mark.parametrize(
    "payload",
    [
        {"name": " ", "email": "asha@example.com", "message": "Hello"},
        {"name": "Asha", "email": "asha@example.com", "message": "   "},
        {"name": "Asha", "email": "not-an-email", "message": "Hello"},
        {"name": "Asha", "email": "asha@example.com", "message": "Hello", "role": "admin"},
        {"name": "x" * 121, "email": "asha@example.com", "message": "Hello"},
    ],
)
def test_contact_request_rejects_invalid_payloads(payload: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        ContactRequest(**payload)


def test_profile_update_tracks_only_provided_fields() -> None:
    payload = ProfileUpdateRequest(full_name="  Asha Rao  ")

    assert payload.full_name == "Asha Rao"
    assert payload.phone is None
    assert payload.model_fields_set == {"full_name"}


def test_profile_update_allows_clearing_fields() -> None:
    payload = ProfileUpdateRequest(full_name="   ", phone=" ")

    assert payload.full_name is None
    assert payload.phone is None
    assert payload.model_fields_set == {"full_name", "phone"}


@pytest.mark.parametrize(
    "payload",
    [
        {"role": "admin"},
        {"email": "someone@example.com"},
        {"id": "00000000-0000-0000-0000-000000000000"},
        {"full_name": "x" * 201},
        {"phone": "1" * 33},
    ],
)
def test_profile_update_rejects_immutable_or_invalid_fields(
    payload: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(**payload)
