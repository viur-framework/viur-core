"""
A one-time code of the second factor is only accepted once per account, and not after a newer one:
  UserSecondFactorAuthentication._use_time_step  - stores the last used time step in a bone of the account
  TimeBasedOTP.otp, AuthenticatorOTP.authenticator_otp  - refuse a used code like a wrong one
"""
import datetime
import os
import sys
from unittest import mock

import pyotp

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from modules.test_user_rank_protection import UserRankTestCase  # noqa: E402
from modules.test_user_second_factor import SecondFactorTestCase  # noqa: E402

SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


class TestUseTimeStep(UserRankTestCase):
    """Runs on the real UserSkel with the bones of both second factors."""

    def setUp(self):
        super().setUp()
        from viur.core import db
        from viur.core.modules.user import AuthenticatorOTP, TimeBasedOTP

        self.enterContext(mock.patch.object(db, "run_in_transaction", side_effect=lambda func, *args: func(*args)))
        self.provider = object.__new__(TimeBasedOTP)
        self.provider._user_module = self.module

        skel_cls = self.module._resolveSkelCls()
        for factor in (TimeBasedOTP, AuthenticatorOTP):
            factor.patch_user_skel(skel_cls)

    def test_a_step_is_accepted_once_and_not_after_a_newer_one(self):
        use = self.provider._use_time_step

        self.assertTrue(use(self.other, "otp_last_step", 100))
        self.assertFalse(use(self.other, "otp_last_step", 100))
        self.assertFalse(use(self.other, "otp_last_step", 99))
        self.assertTrue(use(self.other, "otp_last_step", 101))
        self.assertEqual(self.stored(self.other)["otp_last_step"], 101)

    def test_accounts_and_factors_are_independent(self):
        use = self.provider._use_time_step

        self.assertTrue(use(self.other, "otp_last_step", 100))
        self.assertTrue(use(self.other, "otp_app_last_step", 100))
        self.assertTrue(use(self.root, "otp_last_step", 100))


class TestReplay(SecondFactorTestCase):
    def setUp(self):
        super().setUp()
        self.used = {}

    def use_time_step(self, user_key, bone_name, step):
        """In-memory stand-in for _use_time_step."""
        if self.used.get(bone_name, -1) >= step:
            return False
        self.used[bone_name] = step
        return True

    def test_time_based_otp_refuses_a_used_code(self):
        from viur.core.modules.user import TimeBasedOTP

        provider, edit = self._factor(TimeBasedOTP)
        provider._user_module._resolveSkelCls.return_value.kindName = "user"
        provider._use_time_step = mock.Mock(side_effect=self.use_time_step)
        conf = {"key": "1", "secret": "00" * 20, "interval": 60, "timedrift": 0.0}
        session = self._session(conf)

        with mock.patch.object(TimeBasedOTP, "verify", return_value=0):
            TimeBasedOTP.otp._func(provider, otptoken="123456")
            provider._user_module.secondFactorSucceeded.assert_called_once()

            session["_otp_user"] = conf  # the login deleted it
            TimeBasedOTP.otp._func(provider, otptoken="123456")

        provider._user_module.secondFactorSucceeded.assert_called_once()
        edit.assert_called_once()

    def test_authenticator_otp_refuses_a_used_code(self):
        from viur.core.modules import user as user_mod

        provider, edit = self._factor(user_mod.AuthenticatorOTP)
        provider._use_time_step = mock.Mock(side_effect=self.use_time_step)
        self._session({"attempts": 0})
        code = pyotp.TOTP(SECRET).now()

        with mock.patch.object(user_mod.db, "get", return_value={"otp_app_secret": SECRET}):
            user_mod.AuthenticatorOTP.authenticator_otp._func(provider, otptoken=code)
            user_mod.AuthenticatorOTP.authenticator_otp._func(provider, otptoken=code)

        provider._user_module.secondFactorSucceeded.assert_called_once()
        edit.assert_called_once()
        now = datetime.datetime.now(datetime.timezone.utc)
        self.assertEqual(self.used["otp_app_last_step"], pyotp.TOTP(SECRET).timecode(now))
