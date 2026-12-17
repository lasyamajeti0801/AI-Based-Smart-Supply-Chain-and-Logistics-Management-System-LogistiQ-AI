"""Tests for password reset request, token confirmation, and password change."""

import re

import pytest
from accounts.models import User
from django.core import mail
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_password_reset_and_change_flow() -> None:
    user = User.objects.create_user(
        email="recover@logistiq.io",
        password="InitialPassword123!",
        full_name="Recover User",
    )
    client = APIClient()

    # Unknown email still returns generic 200 without leaking user existence
    unknown_resp = client.post(
        "/api/auth/password-reset/request/",
        {"email": "nobody@logistiq.io"},
        format="json",
    )
    assert unknown_resp.status_code == 200
    assert len(mail.outbox) == 0

    req_resp = client.post(
        "/api/auth/password-reset/request/",
        {"email": "recover@logistiq.io"},
        format="json",
    )
    assert req_resp.status_code == 200
    assert len(mail.outbox) == 1

    match = re.search(r"uid=([^\s]+)\s+and\s+token=([^\s]+)", mail.outbox[0].body)
    assert match is not None
    uid, token = match.groups()

    bad_confirm = client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": uid, "token": "bad-token", "new_password": "NewPassword456!"},
        format="json",
    )
    assert bad_confirm.status_code == 400

    confirm_resp = client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": uid, "token": token, "new_password": "NewPassword456!"},
        format="json",
    )
    assert confirm_resp.status_code == 200

    user.refresh_from_db()
    assert user.check_password("NewPassword456!")

    client.force_authenticate(user=user)
    change_resp = client.post(
        "/api/auth/password-change/",
        {"current_password": "NewPassword456!", "new_password": "FinalPassword789!"},
        format="json",
    )
    assert change_resp.status_code == 200
    user.refresh_from_db()
    assert user.check_password("FinalPassword789!")
