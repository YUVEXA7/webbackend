"""Integration tests for database constraints on core application tables."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.contact import ContactSubmission
from app.models.course import Course, Module
from app.models.enrollment import Enrollment, ModuleProgress
from app.models.payment import Order, Payment, PaymentEvent, Refund
from app.models.profile import Profile

NOW = datetime(2026, 1, 1, tzinfo=UTC)


async def _expect_integrity_error(session: AsyncSession, instance: object) -> None:
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(instance)
            await session.flush()


def _course(**overrides: Any) -> Course:
    values: dict[str, Any] = {
        "slug": "constraint-course",
        "sort_order": 1,
        "title": "Constraint Course",
        "badge": "Badge",
        "summary": "Summary",
        "intro": "Intro",
        "meta": "Meta",
    }
    values.update(overrides)
    return Course(**values)


async def _create_profile(
    session: AsyncSession,
    *,
    email: str = "student@example.com",
    full_name: str = "Student",
) -> Profile:
    """Create a Supabase auth user and return the trigger-created profile."""

    user_id = uuid.uuid4()
    await session.execute(
        text(
            """
            INSERT INTO auth.users (id, email, raw_user_meta_data)
            VALUES (:id, :email, CAST(:metadata AS jsonb))
            """
        ),
        {
            "id": user_id,
            "email": email,
            "metadata": json.dumps({"full_name": full_name}),
        },
    )
    profile = await session.get(Profile, user_id)
    assert profile is not None
    return profile


async def test_course_constraints(db_session: AsyncSession) -> None:
    async with db_session.begin():
        valid = _course(slug="valid-course", price_paise=None)
        db_session.add(valid)
        await db_session.flush()

        await _expect_integrity_error(db_session, _course(slug="valid-course"))
        await _expect_integrity_error(db_session, _course(slug="zero-price", price_paise=0))
        await _expect_integrity_error(db_session, _course(slug="negative-price", price_paise=-100))
        await _expect_integrity_error(db_session, _course(slug="Invalid Slug"))
        await _expect_integrity_error(db_session, _course(slug="bad-order", sort_order=0))
        await _expect_integrity_error(
            db_session, _course(slug="bad-roles", roles={"not": "a-list"})
        )

        assert valid.price_paise is None


async def test_video_module_constraints(db_session: AsyncSession) -> None:
    async with db_session.begin():
        course = _course()
        db_session.add(course)
        await db_session.flush()

        pending = Module(course_id=course.id, position=1, title="No video yet")
        ready = Module(
            course_id=course.id,
            position=2,
            title="Ready video",
            video_provider="bunny",
            video_asset_id="bunny-asset-1",
            video_status="ready",
            duration_seconds=600,
        )
        db_session.add_all([pending, ready])
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            Module(course_id=course.id, position=0, title="Zero position"),
        )
        await _expect_integrity_error(
            db_session,
            Module(
                course_id=course.id,
                position=3,
                title="Ready without asset",
                video_status="ready",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Module(
                course_id=course.id,
                position=3,
                title="Unpaired provider",
                video_provider="bunny",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Module(
                course_id=course.id,
                position=3,
                title="Wrong provider",
                video_provider="vimeo",
                video_asset_id="vimeo-asset-1",
                video_status="ready",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Module(
                course_id=course.id,
                position=3,
                title="Duplicate asset",
                video_provider="bunny",
                video_asset_id="bunny-asset-1",
                video_status="ready",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Module(
                course_id=course.id,
                position=3,
                title="Zero duration",
                video_provider="bunny",
                video_asset_id="bunny-asset-2",
                video_status="ready",
                duration_seconds=0,
            ),
        )


async def test_enrollment_and_progress_constraints(db_session: AsyncSession) -> None:
    async with db_session.begin():
        profiles = [
            await _create_profile(db_session, email=f"student-{index}@example.com")
            for index in range(4)
        ]
        courses = [
            _course(slug="enrollment-course-1", sort_order=1),
            _course(slug="enrollment-course-2", sort_order=2),
        ]
        db_session.add_all(courses)
        await db_session.flush()
        first_course = courses[0]
        module = Module(course_id=first_course.id, position=1, title="Module")
        db_session.add(module)
        await db_session.flush()

        enrollment = Enrollment(
            user_id=profiles[0].id,
            course_id=first_course.id,
        )
        db_session.add(enrollment)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            Enrollment(user_id=profiles[0].id, course_id=first_course.id),
        )
        await _expect_integrity_error(
            db_session,
            Enrollment(
                user_id=profiles[1].id,
                course_id=first_course.id,
                status="revoked",
                revoked_at=None,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Enrollment(
                user_id=profiles[2].id,
                course_id=first_course.id,
                revoked_at=NOW,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Enrollment(
                user_id=profiles[3].id,
                course_id=first_course.id,
                status="paused",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Enrollment(
                user_id=profiles[0].id,
                course_id=courses[1].id,
                source="unknown",
            ),
        )

        progress = ModuleProgress(enrollment_id=enrollment.id, module_id=module.id)
        db_session.add(progress)
        await db_session.flush()
        await _expect_integrity_error(
            db_session, ModuleProgress(enrollment_id=enrollment.id, module_id=module.id)
        )


async def test_orders_payments_events_and_refunds_constraints(
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        profile = await _create_profile(db_session)
        course = _course()
        db_session.add(course)
        await db_session.flush()

        pending_one = Order(
            user_id=profile.id,
            course_id=course.id,
            amount_paise=10000,
        )
        pending_two = Order(
            user_id=profile.id,
            course_id=course.id,
            amount_paise=10000,
        )
        paid_order = Order(
            user_id=profile.id,
            course_id=course.id,
            amount_paise=10000,
            status="paid",
            paid_at=NOW,
            razorpay_order_id="order_valid_1",
        )
        db_session.add_all([pending_one, pending_two, paid_order])
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            Order(
                user_id=profile.id,
                course_id=course.id,
                amount_paise=10000,
                status="paid",
                razorpay_order_id="order_invalid_1",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Order(
                user_id=profile.id,
                course_id=course.id,
                amount_paise=10000,
                paid_at=NOW,
                razorpay_order_id="order_invalid_2",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Order(
                user_id=profile.id,
                course_id=course.id,
                amount_paise=10000,
                razorpay_order_id="order_valid_1",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Order(
                user_id=profile.id,
                course_id=course.id,
                amount_paise=0,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Order(
                user_id=profile.id,
                course_id=course.id,
                amount_paise=10000,
                currency="USD",
            ),
        )

        payment = Payment(
            order_id=paid_order.id,
            razorpay_payment_id="pay_valid_1",
            amount_paise=10000,
            status="captured",
            paid_at=NOW,
        )
        db_session.add(payment)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            Payment(
                order_id=paid_order.id,
                razorpay_payment_id="pay_valid_1",
                amount_paise=10000,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Payment(
                order_id=paid_order.id,
                razorpay_payment_id="pay_invalid_amount",
                amount_paise=0,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Payment(
                order_id=paid_order.id,
                razorpay_payment_id="pay_invalid_status",
                amount_paise=10000,
                status="settled",
            ),
        )

        event = PaymentEvent(
            razorpay_event_id="evt_valid_1",
            event_type="payment.captured",
            payload={"event": "payment.captured"},
        )
        db_session.add(event)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            PaymentEvent(
                razorpay_event_id="evt_valid_1",
                event_type="payment.captured",
                payload={"event": "payment.captured"},
            ),
        )
        await _expect_integrity_error(
            db_session,
            PaymentEvent(
                razorpay_event_id="evt_invalid_payload",
                event_type="payment.captured",
                payload=["not", "an", "object"],
            ),
        )
        await _expect_integrity_error(
            db_session,
            PaymentEvent(
                razorpay_event_id="",
                event_type="payment.captured",
                payload={},
            ),
        )

        refund = Refund(
            payment_id=payment.id,
            razorpay_refund_id="rfnd_valid_1",
            amount_paise=5000,
            status="pending",
        )
        db_session.add(refund)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            Refund(
                payment_id=payment.id,
                razorpay_refund_id="rfnd_valid_1",
                amount_paise=5000,
            ),
        )
        await _expect_integrity_error(
            db_session,
            Refund(
                payment_id=payment.id,
                razorpay_refund_id="rfnd_invalid_processed",
                amount_paise=5000,
                status="processed",
            ),
        )
        await _expect_integrity_error(
            db_session,
            Refund(
                payment_id=payment.id,
                razorpay_refund_id="rfnd_invalid_amount",
                amount_paise=0,
            ),
        )


async def test_contact_and_audit_constraints(db_session: AsyncSession) -> None:
    async with db_session.begin():
        contact = ContactSubmission(
            name="Asha",
            email="asha@example.com",
            message="I would like course details.",
        )
        db_session.add(contact)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            ContactSubmission(name=" ", email="asha@example.com", message="Hello"),
        )
        await _expect_integrity_error(
            db_session,
            ContactSubmission(
                name="Asha",
                email="asha@example.com",
                message="Hello",
                status="archived",
            ),
        )

        audit = AuditLog(action="course.updated", entity_type="course", details={})
        db_session.add(audit)
        await db_session.flush()

        await _expect_integrity_error(
            db_session,
            AuditLog(action=" ", entity_type="course"),
        )
        await _expect_integrity_error(
            db_session,
            AuditLog(action="course.updated", entity_type="course", details=[]),
        )
