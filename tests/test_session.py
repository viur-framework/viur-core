"""Tests for Session.save: a session deleted while its request ran is not written back."""
from unittest import mock

from abstract import ViURTestCase


class TestSessionSave(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import current, db
        from viur.core.session import Session

        self.cookie_key = "stored-session"
        self.stored = {
            "data": {}, "lastseen": 9999999999, "user": Session.GUEST_USER, "static_security_key": "static",
        }
        self.put = self.enterContext(mock.patch.object(db, "put"))
        self.enterContext(mock.patch.object(db, "get", side_effect=lambda key: self.stored))
        self.enterContext(mock.patch.object(db, "delete"))

        self.request = mock.MagicMock(isSSLConnection=True)
        self.request.request.cookies = {Session.cookie_name: self.cookie_key}
        self.request.response.headerlist = []
        current.request.set(self.request)

        self.session = Session()
        current.session.set(self.session)

    def test_loaded_session_is_only_updated(self):
        self.session.load()
        self.session["x"] = 1
        self.session.save()

        self.assertEqual(self.put.call_args.kwargs, {"create": False})

    def test_deleted_session_is_not_created_again(self):
        from viur.core import db

        self.session.load()
        self.put.side_effect = db.NotFound("deleted meanwhile")
        self.session["x"] = 1
        with mock.patch("viur.core.securitykey.clear_session_skeys") as clear_session_skeys:
            self.session.save()

        self.assertEqual(self.put.call_count, 1)  # not created again
        self.assertEqual(self.request.response.headerlist, [])  # no cookie for a session that is gone
        # the cookie of the deleted session is removed from the browser, with its security keys
        self.request.response.unset_cookie.assert_called_once_with(self.session.cookie_name, strict=False)
        clear_session_skeys.assert_called_once_with(self.cookie_key)
        self.assertFalse(self.session.loaded or self.session.stored)

    def test_new_session_is_created(self):
        self.request.request.cookies = {}
        self.session.load()
        self.session["x"] = 1
        self.session.save()

        self.assertEqual(self.put.call_args.kwargs, {})
        self.assertTrue(self.session.stored)

    def test_reset_session_is_created(self):
        self.session.load()
        self.session.reset()  # e.g. at login: a new session with a new key
        self.session.save()

        self.assertEqual(self.put.call_args.kwargs, {})
