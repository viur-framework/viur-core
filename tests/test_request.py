"""Tests for the error rendering and the redirects of :class:`viur.core.request.Router`.

The router is driven through a real WSGI environ; only the session (which would hit the
datastore) and the main app are replaced by stand-ins.

Anything from :mod:`viur.core` is imported inside the test methods, not at module level:
:meth:`ViURTestCase.setUp` has to mock ``google.auth.default`` first, because
:mod:`viur.core.config` resolves the project id while it is being imported.
"""
import json
import re
import types
from unittest import mock
from urllib.parse import unquote

import webob

from abstract import ViURTestCase


class RouterTestCase(ViURTestCase):
    def setUp(self) -> None:
        super().setUp()
        from viur.core.config import conf

        self.conf_backup = {
            "closed_system": conf.security.closed_system,
            "request_preprocessor": conf.request_preprocessor,
            "main_app": conf.main_app,
            "main_resolver": conf.main_resolver,
        }

        # An app without a user module and without error templates, so nothing reaches out
        # to the datastore and the HTML branch falls back to its inline page.
        conf.main_app = types.SimpleNamespace(
            vi=types.SimpleNamespace(),
            render=types.SimpleNamespace(getTemplateFileName=lambda *args, **kwargs: None),
        )
        conf.main_resolver = {}
        conf.request_preprocessor = None

        session_patcher = mock.patch("viur.core.request.session.Session")
        session_patcher.start()
        self.addCleanup(session_patcher.stop)

        # The CSP header cache is only built by viur.core.setup(), which these tests skip.
        csp_patcher = mock.patch.object(conf.security, "content_security_policy", {})
        csp_patcher.start()
        self.addCleanup(csp_patcher.stop)

    def tearDown(self) -> None:
        from viur.core.config import conf
        conf.security.closed_system = self.conf_backup["closed_system"]
        conf.request_preprocessor = self.conf_backup["request_preprocessor"]
        conf.main_app = self.conf_backup["main_app"]
        conf.main_resolver = self.conf_backup["main_resolver"]
        super().tearDown()

    @staticmethod
    def _request(path: str) -> webob.Response:
        from viur.core.request import Router
        return Router(webob.Request.blank(path, base_url="https://localhost").environ).response


class TestRouterErrorFormat(RouterTestCase):
    def assertJsonError(self, response: webob.Response, status: int) -> None:
        self.assertEqual(status, response.status_code)
        self.assertEqual("application/json", response.content_type)
        self.assertEqual(status, json.loads(response.body)["status"])

    def assertHtmlError(self, response: webob.Response, status: int) -> None:
        self.assertEqual(status, response.status_code)
        self.assertNotEqual("application/json", response.content_type)
        self.assertTrue(response.body.startswith(b"<!DOCTYPE html>"))

    def test_closed_system_json_path(self):
        from viur.core.config import conf
        conf.security.closed_system = True
        response = self._request("/json/user/view/self")
        self.assertJsonError(response, 401)
        self.assertEqual("The resource is protected and you don't have the permissions.",
                         response.headers["x-viur-error"])

    def test_closed_system_vi_path(self):
        from viur.core.config import conf
        conf.security.closed_system = True
        self.assertJsonError(self._request("/vi/user/view/self"), 401)

    def test_closed_system_html_path(self):
        from viur.core.config import conf
        conf.security.closed_system = True
        self.assertHtmlError(self._request("/user/view/self"), 401)

    def test_request_preprocessor_raises_on_json_path(self):
        from viur.core import errors
        from viur.core.config import conf

        def preprocessor(path: str) -> str:
            raise errors.Forbidden()

        conf.request_preprocessor = preprocessor
        self.assertJsonError(self._request("/json/user/view/self"), 403)

    def test_request_preprocessor_rewrites_into_json_path(self):
        from viur.core.config import conf
        conf.request_preprocessor = lambda path: path.replace("api/", "json/", 1)
        self.assertJsonError(self._request("/api/unknown"), 404)

    def test_request_preprocessor_rewrites_out_of_json_path(self):
        from viur.core.config import conf
        conf.request_preprocessor = lambda path: path.replace("json/", "", 1)
        self.assertHtmlError(self._request("/json/unknown"), 404)


class TestRouterRedirect(RouterTestCase):
    def _location(self, target: str) -> str:
        from viur.core import errors
        from viur.core.config import conf

        def preprocessor(path: str) -> str:
            raise errors.Redirect(target)

        conf.request_preprocessor = preprocessor
        response = self._request("/")
        self.assertEqual(303, response.status_code)
        return response.headers["Location"]

    def test_encodes_non_ascii_in_utf8(self):
        self.assertEqual("https://localhost/gr%C3%B6%C3%9Fe?farbe=wei%C3%9F", self._location("/größe?farbe=weiß"))

    def test_encodes_spaces(self):
        self.assertEqual("https://localhost/a%20b?q=c%20d", self._location("/a b?q=c d"))

    def test_keeps_safe_characters(self):
        url = "https://example.com/path/x?a=1&b=2+3&c=(x)*!~'$,;:@#section"
        self.assertEqual(url, self._location(url))

    def test_keeps_encoded_query_values(self):
        self.assertEqual("https://localhost/list/?gclid=a%2Bb", self._location("/list/?gclid=a%2Bb"))
        self.assertEqual("https://localhost/list/?q=a%26b%3Dc", self._location("/list/?q=a%26b%3Dc"))

    def test_keeps_encoded_path_segments(self):
        self.assertEqual("https://localhost/file/a%2Fb/c%3Fd", self._location("/file/a%2Fb/c%3Fd"))

    def test_does_not_double_encode(self):
        self.assertEqual("https://localhost/gr%C3%B6%C3%9Fe", self._location("/gr%C3%B6%C3%9Fe"))
        self.assertEqual("https://localhost/a%20b", self._location("/a%20b"))

    def test_encodes_literal_percent(self):
        self.assertEqual("https://localhost/sale?discount=100%25", self._location("/sale?discount=100%"))
        self.assertEqual("https://localhost/sale?discount=50%25off", self._location("/sale?discount=50%off"))


class TestRouterErrorHeader(RouterTestCase):
    # gunicorn rejects a header value beyond Latin-1, and App Engine drops one with Latin-1,
    # so only printable ASCII gets through.
    PRINTABLE_ASCII = re.compile(r"[\x20-\x7e]*")

    def _error_header(self, descr: str) -> str:
        from viur.core import errors
        from viur.core.config import conf

        def preprocessor(path: str) -> str:
            raise errors.BadRequest(descr)

        conf.request_preprocessor = preprocessor
        response = self._request("/json/unknown")
        self.assertEqual(400, response.status_code)
        header = response.headers["x-viur-error"]
        self.assertTrue(self.PRINTABLE_ASCII.fullmatch(header), header)
        return header

    def test_keeps_a_plain_description(self):
        self.assertEqual("Invalid value 'a b' for parameter key", self._error_header(
            "Invalid value 'a b' for parameter key"))

    def test_encodes_latin_1_characters(self):
        header = self._error_header("Ung\u00fcltige Gr\u00f6\u00dfe")
        self.assertEqual("Ung%C3%BCltige Gr%C3%B6%C3%9Fe", header)
        self.assertEqual("Ung\u00fcltige Gr\u00f6\u00dfe", unquote(header))

    def test_encodes_characters_beyond_latin_1(self):
        header = self._error_header("Invalid filename 'Plan \u2013 5 \u20ac.jpeg'")
        self.assertEqual("Invalid filename 'Plan %E2%80%93 5 %E2%82%AC.jpeg'", header)

    def test_encodes_control_characters(self):
        header = self._error_header("first\nsecond\r\x00\x7f\ufffd")
        self.assertEqual("first%0Asecond%0D%00%7F%EF%BF%BD", header)
        self.assertEqual("first\nsecond\r\x00\x7f\ufffd", unquote(header))

    def test_encodes_a_literal_percent(self):
        header = self._error_header("Discount 50%E2 off")
        self.assertEqual("Discount 50%25E2 off", header)
        self.assertEqual("Discount 50%E2 off", unquote(header))

    def test_keeps_a_description_at_the_limit(self):
        self.assertEqual("a" * 500, self._error_header("a" * 500))

    def test_cuts_a_long_description(self):
        self.assertEqual("a" * 497 + "...", self._error_header("a" * 501))

    def test_cuts_at_a_character_boundary(self):
        header = self._error_header("\u2013" * 100)
        self.assertEqual("%E2%80%93" * 55 + "...", header)
        self.assertEqual("\u2013" * 55, unquote(header[:-3]))

    def test_limit_is_configurable(self):
        from viur.core.config import conf
        with mock.patch.object(conf, "max_error_header_length", 10):
            self.assertEqual("abcdefg...", self._error_header("abcdefghijk"))
        with mock.patch.object(conf, "max_error_header_length", None):
            self.assertEqual("a" * 2000, self._error_header("a" * 2000))


class TestRouterInvalidQueryString(RouterTestCase):
    def test_invalid_utf8_is_bad_request(self):
        self.assertEqual(400, self._request("/json/unknown?a=%FF").status_code)
        self.assertEqual(400, self._request("/json/unknown?custom_size=false%C0%A7%C0%A2").status_code)


class TestRouterForcePost(RouterTestCase):
    def setUp(self) -> None:
        super().setUp()
        from viur.core.config import conf
        from viur.core.decorators import exposed, force_post

        self.calls = []

        @exposed
        @force_post
        def action():
            self.calls.append("action")
            return "done"

        conf.main_resolver = {"action": action}

    def _send(self, method: str) -> webob.Response:
        from viur.core.request import Router
        return Router(webob.Request.blank("/action", method=method, base_url="https://localhost").environ).response

    def test_get_is_rejected(self):
        self.assertEqual(self._send("GET").status_int, 405)
        self.assertEqual(self.calls, [])

    def test_options_preflight_is_answered_without_calling_the_method(self):
        response = self._send("OPTIONS")
        self.assertEqual(response.status_int, 204)
        self.assertEqual(response.headers["Allow"], "POST")
        self.assertEqual(self.calls, [])
