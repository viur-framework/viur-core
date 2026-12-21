"""
Credentials are only accepted in the body of a POST, so they don't end up in URLs and with it in access and proxy logs:
  UserPassword.login                  - name and password
  TimeBasedOTP.otp                    - otptoken
  AuthenticatorOTP.authenticator_otp  - otptoken
"""
import os
import sys
import urllib.parse
from unittest import mock

import webob

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402


class _Checked(Exception):
    """Raised by the rate limit: the request got past the form to the credential check."""


class TestCredentialsOnlyInTheBody(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core.modules.user import UserPassword
        from viur.core.ratelimit import RateLimit

        self.auth = object.__new__(UserPassword)
        self.auth._user_module = mock.MagicMock()
        self.auth._user_module.render.render.return_value = "login form"
        self.auth.loginRateLimit = mock.Mock(spec=RateLimit)
        self.auth.loginRateLimit.assertQuotaIsAvailable.side_effect = _Checked

    def _request(self, method: str, query: dict = None, body: dict = None):
        from viur.core import current

        request = mock.MagicMock(isPostRequest=method == "POST", skey_checked=True)
        request.request = webob.Request.blank(
            f"/user/login?{urllib.parse.urlencode(query or {})}", method=method, POST=body if method == "POST" else None
        )
        current.request.set(request)
        return dict(request.request.params)

    def test_credentials_in_the_query_are_refused(self):
        from viur.core import errors
        from viur.core.modules.user import AuthenticatorOTP, TimeBasedOTP, UserPassword

        for method, params in (
            (UserPassword.login, {"name": "alice@example.com", "password": "Secret-2026!a"}),
            (TimeBasedOTP.otp, {"otptoken": "123456"}),
            (AuthenticatorOTP.authenticator_otp, {"otptoken": "123456"}),
        ):
            for http_method in ("GET", "POST"):
                with self.subTest(method=method.__name__, http_method=http_method):
                    kwargs = self._request(http_method, query=params)
                    with mock.patch.object(method, "_func") as func, self.assertRaises(errors.BadRequest):
                        method(object(), **kwargs)
                    func.assert_not_called()

    def test_login_without_credentials_renders_the_form(self):
        from viur.core.modules.user import UserPassword

        self._request("GET")
        self.assertEqual(UserPassword.login(self.auth), "login form")

    def test_login_with_credentials_in_the_body_checks_them(self):
        from viur.core.modules.user import UserPassword

        kwargs = self._request("POST", body={"name": "alice@example.com", "password": "Secret-2026!a"})
        with self.assertRaises(_Checked):
            UserPassword.login(self.auth, **kwargs)
