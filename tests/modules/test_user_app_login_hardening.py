"""
Tests for the hardened App Login Flow:
  User.get_cookie_for_app  - without redirect_to, another site cannot fetch the cookie; the cookie lands in the
                             query of redirect_to (the whitelist itself is covered by upstream)
  User.apply_login_cookie  - the redirect of get_cookie_for_app into it switches the session
"""
import os
import sys
import unittest
import urllib.parse
from unittest import mock

import webob

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402

PROJECT_ID = "myapp"


class FakeDatastore:
    """Tiny in-memory substitute for db.put / db.get / db.delete."""

    def __init__(self):
        self.store: dict = {}

    def put(self, entity):
        for item in entity if isinstance(entity, list) else [entity]:
            self.store[item.key] = item

    def get(self, key):
        return self.store.get(key)

    def delete(self, key):
        self.store.pop(getattr(key, "key", key), None)


class AppLoginTestCase(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import conf, current, db

        self.addCleanup(mock.patch.stopall)
        self.addCleanup(setattr, conf.user, "redirect_whitelist", conf.user.redirect_whitelist)

        self.fake_db = FakeDatastore()
        mock.patch("viur.core.db.put", side_effect=self.fake_db.put).start()
        mock.patch("viur.core.db.get", side_effect=self.fake_db.get).start()
        mock.patch("viur.core.db.delete", side_effect=self.fake_db.delete).start()

        user_entity = db.Entity(db.Key("user", "test-user"))
        user_entity["name"] = "Test"
        user = mock.MagicMock()
        user.dbEntity = user_entity
        user.__getitem__.side_effect = lambda k: {"key": user_entity.key, "access": ["root"]}.get(k)
        current.user.set(user)

        self.session = mock.MagicMock()
        self.session.cookie_key = "user-session"
        current.session.set(self.session)

    def _route(self, path: str, method: str = "GET", params: dict | None = None, headers: dict | None = None):
        """Route a request through Router._route, which enforces the HTTP method and runs the method's guards.

        *path* may also be a URL without query, to request it from that host.

        The Router is built without its __init__, which would run the whole request including error rendering.
        """
        from viur.core import current
        from viur.core.request import Router

        params = params or {}
        if method == "GET":
            request = webob.Request.blank(f"{path}?{urllib.parse.urlencode(params)}", headers=headers)
        else:
            request = webob.Request.blank(path, method=method, POST=params, headers=headers)

        router = object.__new__(Router)
        router.request = request
        router.response = webob.Response()
        router.method = request.method.lower()
        router.isPostRequest = router.method == "post"
        router.internalRequest = False
        router.disableCache = False
        router.skey_checked = False
        router.is_deferred = False
        router.pendingTasks = []
        router.args, router.kwargs, router.context = (), {}, {}
        router.template_style = None
        router.cors_headers = ()
        router.path, router.path_list = "", ()
        current.request.set(router)

        from viur.core import conf
        from viur.core.modules.user import User
        user = object.__new__(User)
        user.modulePath = "/json/user"
        mock.patch.object(conf, "main_resolver", {"json": {"user": {
            "get_cookie_for_app": user.get_cookie_for_app,
            "apply_login_cookie": user.apply_login_cookie,
        }}}, create=True).start()
        router._parse_path(request.path_info)
        router._route()
        return router

    def _app_sessions(self) -> list:
        return [e for e in self.fake_db.store.values() if e.get("data", {}).get("is_app_session")]


class TestAppLoginFlow(AppLoginTestCase):
    """get_cookie_for_app and the redirect into apply_login_cookie."""

    def setUp(self):
        super().setUp()
        from viur.core import conf
        mock.patch("viur.core.config._project_id", PROJECT_ID).start()
        # the built-in default of conf.user.redirect_whitelist, for this project ID
        conf.user.redirect_whitelist = type(conf.user).redirect_whitelist(None)

    def _get_cookie(self, redirect_to: str, fetch_site: str | None):
        headers = {"Sec-Fetch-Site": fetch_site} if fetch_site else {}
        return self._route("/json/user/get_cookie_for_app", params={"redirect_to": redirect_to}, headers=headers)

    def assert_redirected(self, redirect_to: str, fetch_site: str | None = "none") -> urllib.parse.SplitResult:
        """Assert a redirect to *redirect_to* that carries cookie and app in its query; returns the parsed URL."""
        from viur.core import errors
        with self.assertRaises(errors.Redirect) as ctx:
            self._get_cookie(redirect_to, fetch_site)
        url = urllib.parse.urlsplit(ctx.exception.url)
        expected = urllib.parse.urlsplit(redirect_to)
        self.assertEqual(url[:3], expected[:3])  # scheme, netloc, path
        self.assertEqual(url.fragment, expected.fragment)
        query = urllib.parse.parse_qs(url.query)
        self.assertIn("cookie", query)
        self.assertIn("app", query)
        return url

    def assert_refused(self, redirect_to: str, fetch_site: str | None = "none"):
        from viur.core import errors
        sessions = len(self._app_sessions())
        with self.assertRaises(errors.Forbidden):
            self._get_cookie(redirect_to, fetch_site)
        self.assertEqual(len(self._app_sessions()), sessions, "no session may be created for a refused target")

    def test_default_refuses_foreign_hosts(self):
        for url in (
            f"https://{PROJECT_ID}.appspot.com.attacker.example/",  # suffix after the host
            f"https://attacker.example/{PROJECT_ID}.appspot.com",  # project host in the path
            f"https://attacker-{PROJECT_ID}.appspot.com/",  # another App Engine project
            f"https://attacker.example/?{PROJECT_ID}.appspot.com",
            "http://localhost:1@attacker.example/",  # user info
            "http://localhost:@attacker.example/",
            f"https://attacker.example\\@{PROJECT_ID}.appspot.com/",  # browsers read "\" as "/"
            "http://localhost:60000.attacker.example/",  # host part in the port
            "http://localhost.attacker.example:8080/",
            f"https://{PROJECT_ID}.appspot.com:8443/",  # port not in the entry
            f"http://{PROJECT_ID}.appspot.com/",  # scheme
            "https://localhost:60000/",
            "javascript:alert(1)//localhost:1",
            f"https:attacker.example/{PROJECT_ID}.appspot.com",
            f"https://{PROJECT_ID}.appspot.com。attacker.example/",  # non-ASCII
            "http://[localhost:60000/",  # not parseable
        ):
            with self.subTest(url=url):
                self.assert_refused(url)

    def test_cookie_and_app_are_in_the_query_of_the_target(self):
        from viur.core import conf
        url = self.assert_redirected("http://localhost:60000/cb#result")
        self.assertEqual(url.fragment, "result")
        url = self.assert_redirected("http://localhost:60000/cb?x=1#result")
        self.assertEqual(urllib.parse.parse_qs(url.query)["x"], ["1"])
        self.assertEqual(urllib.parse.parse_qs(url.query)["app"], [str(conf.instance.project_id)])

    def test_line_breaks_of_the_target_do_not_reach_the_location(self):
        from viur.core import errors
        with self.assertRaises(errors.Redirect) as ctx:
            self._get_cookie("http://localhost:60000/cb\r\nX-Injected: 1", "none")
        self.assertNotIn("\r", ctx.exception.url)
        self.assertNotIn("\n", ctx.exception.url)

    def test_redirect_is_accepted_from_any_origin(self):
        # e.g. a link from another version: "cross-site" on appspot.com, a public suffix, "same-site" on a custom domain
        for fetch_site in ("none", "same-origin", "same-site", "cross-site", None):
            with self.subTest(fetch_site=fetch_site):
                self.assert_redirected(f"https://v1-dot-{PROJECT_ID}.appspot.com/", fetch_site=fetch_site)

    def test_direct_call_without_redirect_needs_no_fetch_metadata(self):
        """Without redirect_to the cookie is returned to the caller; non-browser clients send no Sec-Fetch-Site."""
        from viur.core import errors
        from viur.core.session import Session
        router = self._route("/json/user/get_cookie_for_app")
        self.assertEqual(router.response.headers["Content-Type"], "text/plain")
        self.assertTrue(router.response.text.startswith(f"{Session.cookie_name}="))
        for fetch_site in ("cross-site", "same-site"):
            with self.subTest(fetch_site=fetch_site), self.assertRaises(errors.Forbidden):
                self._route("/json/user/get_cookie_for_app", headers={"Sec-Fetch-Site": fetch_site})

    def test_redirect_into_apply_login_cookie_switches_the_session(self):
        """
        The redirect of get_cookie_for_app into apply_login_cookie, as existing integrations use it: without a
        security key, apply_login_cookie starts the flow again with one of its own session, and only then switches.
        """
        from viur.core import current, errors
        from viur.core.session import Session

        def follow(url: str, headers: dict = None) -> str:
            """The browser follows a redirect: a GET to the URL."""
            url = urllib.parse.urlsplit(url)
            with self.assertRaises(errors.Redirect) as ctx:
                self._route(url._replace(query="").geturl(), params=dict(urllib.parse.parse_qsl(url.query)),
                            headers=headers)
            return ctx.exception.url

        # A link from another version of the app opens the flow
        with self.assertRaises(errors.Redirect) as ctx:
            self._get_cookie(f"https://{PROJECT_ID}.appspot.com/json/user/apply_login_cookie", "cross-site")

        # apply_login_cookie without security key ignores the cookie and starts the flow again with its own key
        url = follow(ctx.exception.url, {"Sec-Fetch-Site": "cross-site"})
        self.assertTrue(urllib.parse.urlsplit(url).path.endswith("/json/user/get_cookie_for_app"))
        self.session.reset.assert_not_called()

        # get_cookie_for_app sends the browser back to apply_login_cookie, now with the security key
        url = follow(follow(url, {"Sec-Fetch-Site": "cross-site"}), {"Sec-Fetch-Site": "cross-site"})

        self.assertEqual(url, "/")
        self.session.reset.assert_called_once()
        self.session.load.assert_called_once()
        app_key = current.request.get().request.cookies[Session.cookie_name]
        self.assertIn(app_key, [entity.key.id_or_name for entity in self._app_sessions()])


if __name__ == "__main__":
    unittest.main()
