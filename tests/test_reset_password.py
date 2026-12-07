from unittest.mock import patch

import pytest

from auth.auth import _verify_password, reset_password


@pytest.fixture
def database():
    with patch("auth.auth.database") as database, \
            patch("auth.auth._initialize_users_collection", return_value=True), \
            patch("auth.auth.use_attempt", return_value=(True, 0)):
        yield database


def test_reset_rejects_bad_input_without_writing(database):
    database.read_one.return_value = None
    assert not reset_password("not-an-email", "long enough")[0]
    assert not reset_password("a@kent.edu", "short")[0]
    assert not reset_password("missing@kent.edu", "long enough")[0]
    database.update_one.assert_not_called()


def test_professor_accounts_cannot_be_reset(database):
    database.read_one.return_value = {"permissions": "professor"}
    assert not reset_password("prof@kent.edu", "long enough")[0]
    database.update_one.assert_not_called()


def test_reset_is_rate_limited(database):
    with patch("auth.auth.use_attempt", return_value=(False, 60)):
        assert not reset_password("a@kent.edu", "long enough")[0]
    database.update_one.assert_not_called()


def test_reset_stores_a_hash_for_the_normalized_email(database):
    database.read_one.return_value = {"permissions": "student"}
    assert reset_password("  A@Kent.edu ", "new password")[0]
    _, query, fields = database.update_one.call_args.args
    assert query == {"email": "a@kent.edu"}
    assert _verify_password("new password", fields["password_hash"])
