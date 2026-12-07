from unittest.mock import patch

from auth.auth import _verify_password, reset_password


def test_reset_rejects_bad_input_without_writing():
    with patch("auth.auth.database") as database, patch("auth.auth._initialize_users_collection", return_value=True):
        database.read_one.return_value = None
        assert not reset_password("not-an-email", "long enough")[0]
        assert not reset_password("a@kent.edu", "short")[0]
        assert not reset_password("missing@kent.edu", "long enough")[0]
        database.update_one.assert_not_called()


def test_reset_stores_a_hash_for_the_normalized_email():
    with patch("auth.auth.database") as database, patch("auth.auth._initialize_users_collection", return_value=True):
        database.read_one.return_value = {"email": "a@kent.edu"}
        assert reset_password("  A@Kent.edu ", "new password")[0]
        _, query, fields = database.update_one.call_args.args
        assert query == {"email": "a@kent.edu"}
        assert _verify_password("new password", fields["password_hash"])
