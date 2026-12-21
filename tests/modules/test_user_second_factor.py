"""Tests for the template context of the second factor login steps."""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402


class SecondFactorTestCase(ViURTestCase):
    def _factor(self, cls):
        """Build a second factor provider bound to a mocked user module.

        :param cls: The second factor class to instantiate.
        :return: Tuple of the provider and the mocked ``render.edit``.
        """
        user_module = mock.MagicMock()
        user_module.kindName = "user"
        provider = object.__new__(cls)
        provider._user_module = user_module
        provider.modulePath = "/user/f2_test"
        provider.action_url = f"{provider.modulePath}/{cls.ACTION_NAME}"
        from viur.core.ratelimit import RateLimit
        self.rate_limit = self.enterContext(
            mock.patch.object(cls, "second_factor_rate_limit", mock.Mock(spec=RateLimit))
        )
        return provider, user_module.render.edit

    def _session(self, conf: dict) -> dict:
        """Put a session holding the given OTP configuration into the request context."""
        from viur.core import current
        session = mock.MagicMock()
        data = {"_otp_user": conf, "possible_user_key": 1}
        session.get.side_effect = data.get
        session.__getitem__.side_effect = data.__getitem__
        token = current.session.set(session)
        self.addCleanup(current.session.reset, token)
        return data


class TestSecondFactorTemplateParams(SecondFactorTestCase):
    """The login template must get ``name``, ``action_name`` and ``action_url`` the same way on every step.

    ``start`` passes them as ``params``; the "wrong token" responses passed them as plain keyword arguments,
    so a template written for one of the two steps rendered the other one empty.
    """

    def _assert_params(self, edit: mock.Mock, action_name: str):
        edit.assert_called_once()
        kwargs = edit.call_args.kwargs
        self.assertNotIn("action_name", kwargs)
        self.assertEqual(action_name, kwargs["params"]["action_name"])
        self.assertEqual(f"/user/f2_test/{action_name}", kwargs["params"]["action_url"])
        self.assertIn("name", kwargs["params"])

    def test_time_based_otp_wrong_token_uses_params(self):
        from viur.core.modules.user import TimeBasedOTP

        provider, edit = self._factor(TimeBasedOTP)
        self._session({"key": "1", "secret": "00" * 20})
        with mock.patch.object(TimeBasedOTP, "verify", return_value=None):
            TimeBasedOTP.otp._func(provider, otptoken="123456")
        self._assert_params(edit, TimeBasedOTP.ACTION_NAME)

    def test_authenticator_otp_wrong_token_uses_params(self):
        from viur.core.modules import user as user_mod

        provider, edit = self._factor(user_mod.AuthenticatorOTP)
        self._session({"attempts": 0})
        with mock.patch.object(user_mod.db, "get", return_value={"otp_app_secret": "JBSWY3DPEHPK3PXP"}), \
                mock.patch.object(user_mod.AuthenticatorOTP, "verify_otp", return_value=False):
            user_mod.AuthenticatorOTP.authenticator_otp._func(provider, otptoken="123456")
        self._assert_params(edit, user_mod.AuthenticatorOTP.ACTION_NAME)


class TestSecondFactorRateLimit(SecondFactorTestCase):
    """Attempts are counted per account before the token is verified; once used up, the token is not verified."""

    def _exhaust(self):
        from viur.core import errors
        self.rate_limit.assertQuotaIsAvailable.side_effect = errors.TooManyRequests()

    def test_time_based_otp_counts_per_account(self):
        from viur.core import errors
        from viur.core.modules.user import TimeBasedOTP

        provider, _ = self._factor(TimeBasedOTP)
        self._session({"key": "1", "secret": "00" * 20})
        self._exhaust()
        with mock.patch.object(TimeBasedOTP, "verify") as verify, self.assertRaises(errors.TooManyRequests):
            TimeBasedOTP.otp._func(provider, otptoken="123456")

        self.rate_limit.decrementQuota.assert_called_once_with(key="1")
        self.rate_limit.assertQuotaIsAvailable.assert_called_once_with(key="1")
        verify.assert_not_called()

    def test_authenticator_otp_counts_per_account(self):
        from viur.core import errors
        from viur.core.modules import user as user_mod

        provider, _ = self._factor(user_mod.AuthenticatorOTP)
        self._session({"attempts": 0})
        self._exhaust()
        with mock.patch.object(user_mod.db, "get", return_value={"otp_app_secret": "JBSWY3DPEHPK3PXP"}), \
                mock.patch.object(user_mod.AuthenticatorOTP, "verify_otp") as verify, \
                self.assertRaises(errors.TooManyRequests):
            user_mod.AuthenticatorOTP.authenticator_otp._func(provider, otptoken="123456")

        self.rate_limit.decrementQuota.assert_called_once_with(key=1)
        self.rate_limit.assertQuotaIsAvailable.assert_called_once_with(key=1)
        verify.assert_not_called()

    def _authenticator_otp(self, accepted: bool, unused: bool = True):
        """Send a code to AuthenticatorOTP: *accepted* decides whether it is valid, *unused* whether it is new."""
        from viur.core.modules import user as user_mod

        provider, _ = self._factor(user_mod.AuthenticatorOTP)
        self._session({"attempts": 0})
        self.rate_limit.decrementQuota.return_value = "counter-of-this-attempt"
        user = {"otp_app_secret": "JBSWY3DPEHPK3PXP" * 2}
        with mock.patch.object(user_mod.db, "get", return_value=user), \
                mock.patch.object(user_mod.AuthenticatorOTP, "verify_otp", return_value=accepted), \
                mock.patch.object(user_mod.AuthenticatorOTP, "_use_time_step", return_value=unused):
            user_mod.AuthenticatorOTP.authenticator_otp._func(provider, otptoken="123456")
        return provider

    def _time_based_otp(self, accepted: bool, unused: bool = True):
        """Send a code to TimeBasedOTP: *accepted* decides whether it is valid, *unused* whether it is new."""
        from viur.core.modules import user as user_mod

        provider, _ = self._factor(user_mod.TimeBasedOTP)
        self._session({"key": "1", "secret": "00" * 20, "timedrift": 0.0})
        self.rate_limit.decrementQuota.return_value = "counter-of-this-attempt"
        with mock.patch.object(user_mod.TimeBasedOTP, "verify", return_value=0 if accepted else None), \
                mock.patch.object(user_mod.TimeBasedOTP, "_use_time_step", return_value=unused), \
                mock.patch.object(user_mod.db, "key_helper", return_value="user-key"):
            user_mod.TimeBasedOTP.otp._func(provider, otptoken="123456")
        return provider

    def test_accepted_code_gives_the_attempt_back(self):
        for send in (self._authenticator_otp, self._time_based_otp):
            with self.subTest(factor=send.__name__):
                provider = send(accepted=True)
                self.rate_limit.incrementQuota.assert_called_once_with("counter-of-this-attempt")
                provider._user_module.secondFactorSucceeded.assert_called_once()

    def test_wrong_or_used_code_keeps_the_attempt(self):
        for send in (self._authenticator_otp, self._time_based_otp):
            for accepted, unused in ((False, True), (True, False)):
                with self.subTest(factor=send.__name__, accepted=accepted, unused=unused):
                    provider = send(accepted=accepted, unused=unused)
                    self.rate_limit.incrementQuota.assert_not_called()
                    provider._user_module.secondFactorSucceeded.assert_not_called()

    def test_factors_share_the_limit(self):
        from viur.core.modules.user import AuthenticatorOTP, TimeBasedOTP

        self.assertIs(TimeBasedOTP.second_factor_rate_limit, AuthenticatorOTP.second_factor_rate_limit)
