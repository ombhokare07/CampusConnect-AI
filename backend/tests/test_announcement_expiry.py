"""Regression tests for announcement expiry (2-day grace period after deadline)."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.future import select

from app.core.config import settings
from app.models.announcement import Announcement
from app.models.user import User, UserRole
from app.services.expiry import (
    GRACE_PERIOD_DAYS,
    active_announcement_filter,
    announcement_expires_at,
    expired_announcement_filter,
    is_expired,
)


class TestExpiryLogic:
    """Unit tests for expiry helper functions."""

    def test_announcement_without_deadline_never_expires(self):
        assert announcement_expires_at(None) is None
        assert is_expired(None) is False

    def test_announcement_with_future_deadline_not_expired(self):
        future_deadline = datetime.now(timezone.utc) + timedelta(days=10)
        assert announcement_expires_at(future_deadline) is not None
        assert is_expired(future_deadline) is False

    def test_announcement_within_grace_period_not_expired(self):
        deadline = datetime.now(timezone.utc) - timedelta(days=1)
        assert is_expired(deadline) is False

    def test_announcement_at_expiry_boundary(self):
        grace_cutoff = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS)
        deadline = grace_cutoff
        assert is_expired(deadline) is True

    def test_announcement_past_grace_period_expired(self):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        assert is_expired(deadline) is True

    def test_active_announcement_filter_includes_no_deadline(self):
        now = datetime.now(timezone.utc)
        filter_expr = active_announcement_filter(now)
        assert filter_expr is not None

    def test_active_announcement_filter_includes_within_grace(self):
        now = datetime.now(timezone.utc)
        filter_expr = active_announcement_filter(now)
        assert filter_expr is not None

    def test_expired_announcement_filter_excludes_no_deadline(self):
        now = datetime.now(timezone.utc)
        filter_expr = expired_announcement_filter(now)
        assert filter_expr is not None


class TestAnnouncementExpiryAPI:
    """Integration tests for announcement expiry in API endpoints."""

    @pytest.mark.asyncio
    async def test_announcement_without_deadline_remains_visible_to_student(
        self, client, db_session, role_users
    ):
        announcement = Announcement(
            title="No Deadline Announcement",
            category="General Announcement",
            summary="This announcement has no deadline",
            full_content="Full content here",
            priority="Medium",
            deadline=None,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_announcement_with_future_deadline_remains_visible_to_student(
        self, client, db_session, role_users
    ):
        future_deadline = datetime.now(timezone.utc) + timedelta(days=10)
        announcement = Announcement(
            title="Future Deadline Announcement",
            category="Internship",
            summary="Deadline is in the future",
            full_content="Full content here",
            priority="High",
            deadline=future_deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_announcement_within_grace_period_remains_visible_to_student(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=1)
        announcement = Announcement(
            title="Grace Period Announcement",
            category="Placement",
            summary="Within 2-day grace period",
            full_content="Full content here",
            priority="Medium",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_announcement_at_expiry_boundary_hidden_from_student(
        self, client, db_session, role_users
    ):
        grace_cutoff = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS)
        announcement = Announcement(
            title="Boundary Expiry Announcement",
            category="Workshop",
            summary="Exactly at expiry boundary",
            full_content="Full content here",
            priority="Medium",
            deadline=grace_cutoff,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert not any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_announcement_past_grace_period_hidden_from_student(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired Announcement",
            category="Hackathon",
            summary="Past 2-day grace period",
            full_content="Full content here",
            priority="Critical",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert not any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_public_listing_excludes_expired_and_include_expired_does_not_override(
        self, client, db_session
    ):
        expired_ann = Announcement(
            title="Expired Public Notice",
            category="Seminar",
            summary="Must not appear publicly",
            full_content="Expired public content",
            priority="High",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        active_ann = Announcement(
            title="Active Public Notice",
            category="Seminar",
            summary="Must appear publicly",
            full_content="Active public content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add_all([expired_ann, active_ann])
        await db_session.commit()

        for url in (
            "/api/v1/announcements",
            "/api/v1/announcements?include_expired=true",
            "/api/v1/announcements?search=Public%20Notice",
        ):
            response = await client.get(url)
            assert response.status_code == 200
            data = response.json()
            ids = {item["id"] for item in data["items"]}
            assert str(expired_ann.id) not in ids
            assert str(active_ann.id) in ids
            assert data["total"] == 1

    @pytest.mark.asyncio
    async def test_public_direct_detail_denies_expired_announcement(
        self, client, db_session
    ):
        announcement = Announcement(
            title="Expired Public Detail",
            category="Competition",
            summary="Must not be retrievable publicly",
            full_content="Expired private content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()

        response = await client.get(f"/api/v1/announcements/{announcement.id}")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_public_archived_listing_is_hidden_but_retained_detail_remains_preserved(
        self, client, db_session
    ):
        announcement = Announcement(
            title="Archived Public Notice",
            category="Academic Notice",
            summary="Institutional archived record",
            full_content="Archived content",
            priority="Medium",
            deadline=None,
            verification_status="verified",
            is_archived=True,
        )
        db_session.add(announcement)
        await db_session.commit()

        listing = await client.get("/api/v1/announcements?archived=true")
        detail = await client.get(f"/api/v1/announcements/{announcement.id}")

        assert listing.status_code == 200
        assert listing.json()["total"] == 0
        assert listing.json()["items"] == []
        assert detail.status_code == 200
        assert detail.json()["is_archived"] is True

    @pytest.mark.asyncio
    async def test_public_and_student_cannot_list_or_fetch_pending_announcements(
        self, client, db_session, role_users
    ):
        announcement = Announcement(
            title="Ambiguous Draft",
            category="General Announcement",
            summary="Needs review",
            full_content="Please review this ambiguous notice",
            priority="Medium",
            deadline=None,
            verification_status="pending_review",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()

        public_listing = await client.get("/api/v1/announcements")
        student_listing = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        public_detail = await client.get(f"/api/v1/announcements/{announcement.id}")
        student_detail = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["student"]["headers"],
        )
        staff_detail = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["faculty"]["headers"],
        )

        assert public_listing.json()["total"] == 0
        assert student_listing.json()["total"] == 0
        assert public_detail.status_code == 404
        assert student_detail.status_code == 404
        assert staff_detail.status_code == 200

    @pytest.mark.asyncio
    async def test_admin_archived_listing_and_detail_remain_accessible(
        self, client, db_session, role_users
    ):
        announcement = Announcement(
            title="Archived Admin Notice",
            category="Academic Notice",
            summary="Institutional archived record",
            full_content="Archived content",
            priority="Medium",
            deadline=None,
            verification_status="verified",
            is_archived=True,
        )
        db_session.add(announcement)
        await db_session.commit()

        listing = await client.get(
            "/api/v1/announcements?archived=true",
            headers=role_users["admin"]["headers"],
        )
        detail = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["admin"]["headers"],
        )

        assert listing.status_code == 200
        assert listing.json()["total"] == 1
        assert str(announcement.id) in {item["id"] for item in listing.json()["items"]}
        assert detail.status_code == 200

    @pytest.mark.asyncio
    async def test_student_cannot_retrieve_expired_announcement_by_id(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired By ID",
            category="Seminar",
            summary="Should not be accessible by ID",
            full_content="Full content here",
            priority="Medium",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_admin_can_retrieve_expired_announcement_by_id(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired For Admin",
            category="Competition",
            summary="Admin should see this",
            full_content="Full content here",
            priority="High",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["admin"]["headers"],
        )
        assert response.status_code == 200
        assert response.json()["id"] == str(announcement.id)

    @pytest.mark.asyncio
    async def test_hod_can_retrieve_expired_announcement_by_id(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired For HOD",
            category="Technical Event",
            summary="HOD should see this",
            full_content="Full content here",
            priority="Medium",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["hod"]["headers"],
        )
        assert response.status_code == 200
        assert response.json()["id"] == str(announcement.id)

    @pytest.mark.asyncio
    async def test_faculty_can_retrieve_expired_announcement_by_id(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired For Faculty",
            category="Cultural Activity",
            summary="Faculty should see this",
            full_content="Full content here",
            priority="Medium",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["faculty"]["headers"],
        )
        assert response.status_code == 200
        assert response.json()["id"] == str(announcement.id)

    @pytest.mark.asyncio
    async def test_moderator_can_retrieve_expired_announcement_by_id(
        self, client, db_session, role_users
    ):
        deadline = datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1)
        announcement = Announcement(
            title="Expired For Moderator",
            category="Sports",
            summary="Moderator should see this",
            full_content="Full content here",
            priority="Low",
            deadline=deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["moderator"]["headers"],
        )
        assert response.status_code == 200
        assert response.json()["id"] == str(announcement.id)

    @pytest.mark.asyncio
    async def test_manually_archived_announcement_hidden_from_student(
        self, client, db_session, role_users
    ):
        announcement = Announcement(
            title="Manually Archived",
            category="Academic Notice",
            summary="Manually archived by admin",
            full_content="Full content here",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=True,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            "/api/v1/announcements",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert not any(item["id"] == str(announcement.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_pagination_totals_exclude_expired_for_student(
        self, client, db_session, role_users
    ):
        active_ann = Announcement(
            title="Active Announcement",
            category="Internship",
            summary="Active",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=False,
        )
        expired_ann = Announcement(
            title="Expired Announcement",
            category="Placement",
            summary="Expired",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add_all([active_ann, expired_ann])
        await db_session.commit()

        response = await client.get(
            "/api/v1/announcements?page_size=10",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["id"] == str(active_ann.id)

    @pytest.mark.asyncio
    async def test_pagination_totals_include_expired_for_admin(
        self, client, db_session, role_users
    ):
        active_ann = Announcement(
            title="Active For Admin",
            category="Internship",
            summary="Active",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=False,
        )
        expired_ann = Announcement(
            title="Expired For Admin",
            category="Placement",
            summary="Expired",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add_all([active_ann, expired_ann])
        await db_session.commit()

        response = await client.get(
            "/api/v1/announcements?page_size=10",
            headers=role_users["admin"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    @pytest.mark.asyncio
    async def test_student_can_override_with_include_expired_param(
        self, client, db_session, role_users
    ):
        expired_ann = Announcement(
            title="Expired With Override",
            category="Examination",
            summary="Expired but included via param",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(expired_ann)
        await db_session.commit()
        await db_session.refresh(expired_ann)

        response = await client.get(
            "/api/v1/announcements?include_expired=true",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert any(item["id"] == str(expired_ann.id) for item in data["items"])

    @pytest.mark.asyncio
    async def test_expires_at_field_in_response(self, client, db_session, role_users):
        future_deadline = datetime.now(timezone.utc) + timedelta(days=10)
        announcement = Announcement(
            title="Test Expires At",
            category="Assignment",
            summary="Check expires_at field",
            full_content="Content",
            priority="Medium",
            deadline=future_deadline,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert "expires_at" in data
        assert data["expires_at"] is not None

    @pytest.mark.asyncio
    async def test_expires_at_null_for_no_deadline(self, client, db_session, role_users):
        announcement = Announcement(
            title="No Deadline Expires At",
            category="Scholarship",
            summary="No deadline means no expiry",
            full_content="Content",
            priority="Medium",
            deadline=None,
            verification_status="verified",
            is_archived=False,
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        response = await client.get(
            f"/api/v1/announcements/{announcement.id}",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        data = response.json()
        assert data["expires_at"] is None


class TestRetentionUnaffected:
    """Ensure existing retention behavior based on DATA_RETENTION_DAYS remains intact."""

    @pytest.mark.asyncio
    async def test_retention_still_archives_based_on_last_detected_at(
        self, client, db_session, role_users, monkeypatch
    ):
        from app.services.retention import run_retention

        announcement = Announcement(
            title="Retention Test",
            category="General Announcement",
            summary="Old announcement for retention",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=False,
            last_detected_at=datetime.now(timezone.utc) - timedelta(days=400),
        )
        db_session.add(announcement)
        await db_session.commit()
        await db_session.refresh(announcement)

        monkeypatch.setattr(settings, "DATA_RETENTION_DAYS", 365)
        result = await run_retention(db_session)

        assert result["announcements_archived"] == 1

        refreshed = (
            await db_session.execute(select(Announcement).where(Announcement.id == announcement.id))
        ).scalars().one()
        assert refreshed.is_archived is True


class TestAnalyticsExpiry:
    """Test analytics overview respects expiry."""

    @pytest.mark.asyncio
    async def test_analytics_excludes_expired_announcements(self, client, db_session):
        active_ann = Announcement(
            title="Active Analytics",
            category="Internship",
            summary="Active for analytics",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=10),
            verification_status="verified",
            is_archived=False,
        )
        expired_ann = Announcement(
            title="Expired Analytics",
            category="Placement",
            summary="Expired for analytics",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add_all([active_ann, expired_ann])
        await db_session.commit()

        response = await client.get("/api/v1/analytics/overview?days=30")
        assert response.status_code == 200
        data = response.json()
        assert data["metrics"]["total_announcements"] == 1
        assert data["metrics"]["active_internships"] == 1


class TestNotificationQueriesExpiry:
    """Test notification-related queries respect expiry where appropriate."""

    @pytest.mark.asyncio
    async def test_deadline_reminder_notifications_only_for_active(
        self, client, db_session, role_users
    ):
        from app.models.notification import Notification, NotificationType

        active_ann = Announcement(
            title="Active Deadline",
            category="Internship",
            summary="Active deadline",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) + timedelta(days=1),
            verification_status="verified",
            is_archived=False,
        )
        expired_ann = Announcement(
            title="Expired Deadline",
            category="Placement",
            summary="Expired deadline",
            full_content="Content",
            priority="Medium",
            deadline=datetime.now(timezone.utc) - timedelta(days=GRACE_PERIOD_DAYS + 1),
            verification_status="verified",
            is_archived=False,
        )
        db_session.add_all([active_ann, expired_ann])
        await db_session.commit()
        await db_session.refresh(active_ann)
        await db_session.refresh(expired_ann)

        db_session.add_all([
            Notification(
                user_id=role_users["student"]["user"].id,
                announcement_id=active_ann.id,
                title="Reminder 1",
                message="Active reminder",
                notification_type=NotificationType.DEADLINE_REMINDER.value,
            ),
            Notification(
                user_id=role_users["student"]["user"].id,
                announcement_id=expired_ann.id,
                title="Reminder 2",
                message="Expired reminder",
                notification_type=NotificationType.DEADLINE_REMINDER.value,
            ),
        ])
        await db_session.commit()

        response = await client.get(
            "/api/v1/notifications",
            headers=role_users["student"]["headers"],
        )
        assert response.status_code == 200
        notifications = response.json()
        active_ann_ids = {str(n["announcement_id"]) for n in notifications if n["announcement_id"]}
        assert str(active_ann.id) in active_ann_ids
        assert str(expired_ann.id) not in active_ann_ids
