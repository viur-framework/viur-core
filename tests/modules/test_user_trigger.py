"""
Tests for User.trigger (kick, takeover): it changes state, so it requires POST and a security key, and the custom
actions of the admin send one.
"""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402


class TestUserTrigger(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import current
        from viur.core.modules.user import User

        self.user = object.__new__(User)
        self.user.adminInfo = mock.Mock(return_value={})

        request = mock.MagicMock()
        request.skey_checked = False
        current.request.set(request)

    def test_requires_post_and_skey(self):
        from viur.core.modules.user import User

        self.assertEqual(User.trigger.methods, ("POST",))
        self.assertIsNotNone(User.trigger.skey)

    def test_is_rejected_without_skey(self):
        from viur.core import errors

        with self.assertRaises(errors.PreconditionFailed):
            self.user.trigger("kick", "user-key")

        self.user.adminInfo.assert_not_called()

    def test_custom_actions_send_the_skey(self):
        from viur.core.modules.user import User

        self.user.is_admin = mock.Mock(return_value=True)
        actions = User.adminInfo(self.user)["customActions"]
        for action in ("kick", "takeover"):
            with self.subTest(action=action):
                self.assertTrue(actions[f"trigger_{action}"]["url"].endswith("?skey={{skey}}"))
