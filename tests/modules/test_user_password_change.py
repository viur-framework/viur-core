"""
Tests for ending the access to an account once its password changed:
  User.onEdited, UserPassword.pwrecover - end the other sessions and the open password recovery keys
  session.kick_user         - keeps a given session; killSessionByUser is a deprecated alias
"""
import os
import sys
import types
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402
from modules.test_user_rank_protection import NEW_PASSWORD, UserRankTestCase  # noqa: E402


class TestPasswordChange(UserRankTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import current
        from viur.core.modules import user

        self.recovery_keys = mock.MagicMock()
        self.recovery_keys.filter.return_value.iter.return_value = ["recovery-key"]
        self.query = self.enterContext(mock.patch.object(user.db, "Query", return_value=self.recovery_keys))
        self.delete = self.enterContext(mock.patch.object(user.db, "delete"))
        current.session.set(types.SimpleNamespace(cookie_key="own-session"))
        self.login(self.root)

    def test_password_change_ends_other_sessions_and_recovery_keys(self):
        self.module.edit(self.other, password=NEW_PASSWORD)

        from viur.core import securitykey

        self.kill_sessions.assert_called_once_with(self.other, keep="own-session")
        self.query.assert_called_once_with(securitykey.SECURITYKEY_KINDNAME)
        self.recovery_keys.filter.assert_called_once_with("user_name =", "other@example.com")
        self.delete.assert_called_once_with(["recovery-key"])

    def test_edit_without_password_keeps_sessions_and_recovery_keys(self):
        self.module.edit(self.other, firstname="Changed")

        self.kill_sessions.assert_not_called()
        self.recovery_keys.filter.assert_not_called()

    def test_password_recovery_revokes_access(self):
        from viur.core import securitykey
        from viur.core.modules.user import UserPassword
        from viur.core.ratelimit import RateLimit

        user_module = mock.MagicMock()
        user_skel = user_module.viewSkel.return_value.all.return_value.filter.return_value.getSkel.return_value
        provider = object.__new__(UserPassword)
        provider._user_module = user_module
        provider.start_url = "/login"

        with (
            mock.patch.object(securitykey, "validate", return_value={"user_name": "other@example.com"}),
            mock.patch.object(UserPassword, "passwordRecoveryRateLimit", mock.Mock(spec=RateLimit)),
        ):
            provider.pwrecover(recovery_key="recovery-key", skey="skey", password=NEW_PASSWORD)

        user_skel.write.assert_called_once()
        user_module.revoke_account_access.assert_called_once_with(user_skel)


class TestKickUser(ViURTestCase):
    def test_keeps_the_given_session(self):
        from viur.core import db, session

        entries = [db.Entity(db.Key(session.Session.kindName, name)) for name in ("keep", "other")]
        query = mock.MagicMock()
        query.filter.return_value.iter.return_value = entries
        with (
            mock.patch.object(session.db, "Query", return_value=query),
            mock.patch.object(session.db, "delete") as delete,
        ):
            session.kick_user("user-1", keep="keep")

        query.filter.assert_called_once_with("user =", "user-1")
        delete.assert_called_once_with(entries[1].key)

    def test_guest_sessions_are_deleted_deferred(self):
        from viur.core import session

        with (
            mock.patch.object(session.DeleteSessionsIter, "startIterOnQuery") as start,
            mock.patch.object(session.db, "delete") as delete,
        ):
            session.kick_user(session.Session.GUEST_USER)

        start.assert_called_once()
        delete.assert_not_called()

    def test_kill_session_by_user_is_deprecated(self):
        from viur.core import session

        with self.assertWarns(DeprecationWarning):
            self.assertIs(session.killSessionByUser, session.kick_user)
