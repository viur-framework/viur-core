"""
Tests for UserPrimaryAuthentication.finish_authentication: the hook for steps that change the account (e.g. a password
change after the first login) runs only once all factors succeeded, never before the second factor.
"""
import datetime
import functools
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402

USER_ID = 4711


class FakeSession(dict):
    def markChanged(self):
        pass


class TestFinishAuthentication(ViURTestCase):

    def setUp(self):
        super().setUp()
        from viur.core import current, db
        from viur.core.modules import user as user_mod

        self.user_mod = user_mod
        self.user_key = db.Key("user", USER_ID)
        self.session = FakeSession()
        current.session.set(self.session)

        # The User module, with the methods under test taken from the real class
        um = mock.MagicMock()
        um.secondFactorTimeWindow = datetime.timedelta(minutes=10)
        um.authenticateUser.return_value = "logged in"
        um.baseSkel.return_value.read.return_value = True
        um.baseSkel.return_value.__getitem__.side_effect = lambda name: self.user_key if name == "key" else None
        um.skel = um.baseSkel
        for name in ("continueAuthenticationFlow", "secondFactorSucceeded"):
            setattr(um, name, functools.partial(getattr(user_mod.User, name), um))
        self.um = um

        # A primary authentication whose hook runs a step that changes the account
        class Primary(user_mod.UserPassword):
            def finish_authentication(inner_self, skel):
                self.hook_calls.append(skel["key"])
                return "change your password"

        self.hook_calls = []
        self.primary = Primary("auth_primary", "/user/auth_primary", um)
        um.auth_primary = self.primary

        self.second_factor = mock.Mock(spec=user_mod.TimeBasedOTP)
        self.second_factor.can_handle.return_value = True
        self.second_factor.start.return_value = "enter your code"
        um.secondFactorProviderByClass.return_value = self.second_factor

    def test_hook_waits_for_the_second_factor(self):
        self.um.validAuthenticationMethods = [(type(self.primary), self.user_mod.TimeBasedOTP)]

        self.assertEqual("enter your code", self.primary.next_or_finish(self.um.baseSkel.return_value))
        self.assertEqual([], self.hook_calls)
        self.um.authenticateUser.assert_not_called()

        self.assertEqual("change your password", self.um.secondFactorSucceeded(self.second_factor, self.user_key))
        self.assertEqual([self.user_key], self.hook_calls)
        self.um.authenticateUser.assert_not_called()

    def test_hook_runs_without_a_second_factor(self):
        self.um.validAuthenticationMethods = [(type(self.primary), None)]

        self.assertEqual("change your password", self.primary.next_or_finish(self.um.baseSkel.return_value))
        self.assertEqual([self.user_key], self.hook_calls)

    def test_default_hook_completes_the_login(self):
        provider = self.user_mod.UserPassword("auth_userpassword", "/user/auth_userpassword", self.um)
        self.assertEqual("logged in", provider.finish_authentication(self.um.baseSkel.return_value))
        self.um.authenticateUser.assert_called_once_with(self.user_key)

    def test_login_without_primary_authentication_is_refused(self):
        from viur.core import errors, utils
        self.session.update(possible_user_key=USER_ID, _secondFactorStart=utils.utcNow())  # no _primary_provider

        with self.assertRaises(errors.PreconditionFailed):
            self.um.secondFactorSucceeded(self.second_factor, self.user_key)
        self.assertEqual([], self.hook_calls)
        self.um.authenticateUser.assert_not_called()
