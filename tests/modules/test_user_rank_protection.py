"""
Tests for the rank protection of user accounts, run through the endpoints of the User module with the real
UserSkel (including the access rights it derives from the roles) on an in-memory datastore:
  Only root may edit, delete, clone, take over or kick a root account, and grant root access (also through the
  rights of roles). Only admins (``is_admin``) may set roles, access rights and the credentials of other accounts.
Every non-root case runs with the default ``is_admin`` (root only) and with one a project extended to the role admin.
"""
import copy
import itertools
import os
import sys
import types
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402

PASSWORD = "Initial-Pass-1234"
NEW_PASSWORD = "Changed-Pass-5678"


class FakeDatastore:
    """In-memory stand-in for db.get, db.put, db.delete and db.allocate_ids; entities are copied in and out."""

    def __init__(self):
        self.entities: dict = {}
        self.ids = itertools.count(1000)

    def get(self, key):
        if isinstance(key, (list, tuple, set)):
            return [copy.deepcopy(self.entities[k]) for k in key if k in self.entities]
        return copy.deepcopy(self.entities.get(key))

    def put(self, entity):
        for item in entity if isinstance(entity, list) else [entity]:
            self.entities[item.key] = copy.deepcopy(item)
        return entity

    def delete(self, key):
        for item in key if isinstance(key, (list, tuple, set)) else [key]:
            self.entities.pop(getattr(item, "key", item), None)

    def allocate_ids(self, kind, *args, **kwargs):
        from viur.core import db
        return [db.Key(kind, next(self.ids))]

    def accounts(self) -> dict:
        return {key: entity for key, entity in self.entities.items() if key.kind == "user"}


class NoQuery:
    """db.Query without any result: no relation blocks a deletion, no SEO key is taken."""

    def __init__(self, *args, **kwargs):
        pass

    def filter(self, *args, **kwargs):
        return self

    def getEntry(self):
        return None

    def iter(self, *args, **kwargs):
        return iter(())


class UserRankTestCase(ViURTestCase):
    @classmethod
    def setUpClass(cls):
        # Let MetaSkel accept the in-tree paths when running from the checkout.
        from viur.core import conf
        for path in ("/src/viur/core/skeleton/", "/src/viur/core/"):
            if path not in conf.skeleton_search_path:
                conf.skeleton_search_path = [*conf.skeleton_search_path, path]

    def setUp(self):
        super().setUp()
        from viur.core import conf, current, db
        from viur.core.modules import user
        from viur.core.prototypes import list as list_prototype
        from viur.core.skeleton import tasks as skeleton_tasks

        self.db = FakeDatastore()
        self.module = user.User("user", "/json/user")
        self.module.render = mock.Mock()

        # UserSkel.write derives the access rights from the roles of the modules found here.
        app = types.SimpleNamespace(vi=types.SimpleNamespace(user=self.module))

        self.kill_sessions = self.enterContext(mock.patch.object(user.session, "kick_user"))
        for patch in (
            mock.patch.object(conf, "main_app", app),
            mock.patch.object(db, "get", side_effect=self.db.get),
            mock.patch.object(db, "put", side_effect=self.db.put),
            mock.patch.object(db, "delete", side_effect=self.db.delete),
            mock.patch.object(db, "allocate_ids", side_effect=self.db.allocate_ids),
            mock.patch.object(db, "is_in_transaction", return_value=True),
            mock.patch.object(db, "Query", NoQuery),
            mock.patch.object(skeleton_tasks, "update_relations"),
            mock.patch.object(list_prototype, "flushCache"),
            mock.patch.object(user.session, "update_session_user"),
        ):
            self.enterContext(patch)

        # A POST request whose security key was already checked; the router enforces POST and SSL.
        request = mock.MagicMock()
        request.skey_checked = True
        request.isPostRequest = True
        current.request.set(request)

        # The accounts are written as root would write them.
        self.login(None)
        self.root = self.create_account("root@example.com", ["custom"], access=["root"], otp_app_secret="ROOT-OTP")
        self.user_admin = self.create_account("admin@example.com", ["admin"])
        self.other = self.create_account("other@example.com", ["user"], otp_app_secret="OTHER-OTP")

    def create_account(self, name: str, roles: list[str], access: list[str] = (), **values):
        """Write an active account with a password and return its key."""
        from viur.core.modules.user import Status

        skel = self.module.baseSkel()
        skel["name"] = name
        skel["roles"] = roles
        skel["access"] = list(access)
        skel["status"] = Status.ACTIVE
        skel["password"] = PASSWORD
        for bone_name, value in values.items():
            skel[bone_name] = value

        skel.write()
        return skel["key"]

    def login(self, key):
        from viur.core import current

        if key is None:
            current.user.set(None)
            return

        skel = self.module.baseSkel()
        self.assertTrue(skel.read(key))
        current.user.set(skel)

    def stored(self, key) -> dict:
        return dict(self.db.accounts()[key])

    def stored_by_name(self, name: str) -> dict:
        (entity,) = [entity for entity in self.db.accounts().values() if entity["name"]["val"] == name]
        return dict(entity)

    def assert_password(self, entity: dict, password: str):
        from viur.core.bones.password import encode_password

        stored = entity["password"]
        expected = encode_password(password, stored["salt"], stored["iterations"], stored["dklen"])
        self.assertEqual(stored["pwhash"], expected["pwhash"])


class TestNonRootUserAdmin(UserRankTestCase):
    """An account with the role admin, which grants all rights of the user module, but not root."""

    def setUp(self):
        super().setUp()
        self.login(self.user_admin)

    def test_has_the_rights_of_the_user_module(self):
        access = self.stored(self.user_admin)["access"]
        self.assertTrue({"user-view", "user-edit", "user-add", "user-delete"} <= set(access))
        self.assertNotIn("root", access)

    def test_cannot_edit_root_account(self):
        from viur.core import errors

        before = copy.deepcopy(self.stored(self.root))
        with self.assertRaises(errors.Unauthorized):
            self.module.edit(self.root, password=NEW_PASSWORD, roles=["admin"], firstname="Changed")
        self.assertEqual(self.stored(self.root), before)

    def test_cannot_delete_root_account(self):
        from viur.core import errors

        with self.assertRaises(errors.Unauthorized):
            self.module.delete(self.root)
        self.assertIn(self.root, self.db.accounts())

    def test_cannot_clone_root_account(self):
        from viur.core import errors

        with self.assertRaises(errors.Unauthorized):
            self.module.clone(self.root, name="copy@example.com", password=NEW_PASSWORD)
        self.assertEqual(len(self.db.accounts()), 3)

    def test_roles_and_credentials_of_other_account_are_kept(self):
        before = copy.deepcopy(self.stored(self.other))
        self.module.edit(
            self.other, firstname="Changed", roles=["admin"], password=NEW_PASSWORD, otp_app_secret="NEW-OTP",
        )

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(self.other)
        self.assertEqual(stored["firstname"], "Changed")
        self.assertEqual(stored["roles"], ["user"])
        self.assertEqual(stored["access"], [])
        self.assertEqual(stored["password"], before["password"])
        self.assertEqual(stored["otp_app_secret"], "OTHER-OTP")

    def test_credentials_stay_locked_when_a_project_requires_the_password_on_edit(self):
        edit_skel = self.module.editSkel

        def edit_skel_with_required_password(*args, **kwargs):
            skel = edit_skel(*args, **kwargs)
            skel.password.required = True
            return skel

        self.module.editSkel = edit_skel_with_required_password
        before = copy.deepcopy(self.stored(self.other))
        self.module.edit(self.other, firstname="Changed", password=NEW_PASSWORD, otp_app_secret="NEW-OTP")

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(self.other)
        self.assertEqual(stored["firstname"], "Changed")
        self.assertEqual(stored["password"], before["password"])
        self.assertEqual(stored["otp_app_secret"], "OTHER-OTP")

    def test_empty_credentials_of_other_account_are_kept(self):
        before = copy.deepcopy(self.stored(self.other))
        self.module.edit(self.other, firstname="Changed", password="", otp_app_secret="")

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(self.other)
        self.assertEqual(stored["password"], before["password"])
        self.assertEqual(stored["otp_app_secret"], "OTHER-OTP")

    def test_own_roles_and_access_are_kept(self):
        before = copy.deepcopy(self.stored(self.user_admin))
        self.module.edit("self", firstname="Changed", roles=["custom"], access=["root"])

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(self.user_admin)
        self.assertEqual(stored["roles"], ["admin"])
        self.assertEqual(sorted(stored["access"]), sorted(before["access"]))

    def test_own_password_can_be_changed(self):
        self.module.edit("self", password=NEW_PASSWORD)

        self.module.render.editSuccess.assert_called_once()
        self.assert_password(self.stored(self.user_admin), NEW_PASSWORD)

    def test_clone_of_other_account_gets_the_presets_of_add(self):
        from viur.core.modules.user import Status

        source = self.create_account("source@example.com", ["admin"])
        before = copy.deepcopy(self.stored(source))
        self.module.clone(source, name="copy@example.com", password=NEW_PASSWORD, status=Status.ACTIVE, roles=["admin"])

        self.module.render.editSuccess.assert_called_once()
        clone = self.stored_by_name("copy@example.com")
        self.assertEqual(clone["status"], Status.UNSET)
        self.assertEqual(clone["access"], [])
        self.assertEqual(clone["roles"], ["custom"])
        self.assertEqual(self.stored(source), before)

    def test_clone_takes_the_new_password_and_no_credentials_of_the_source(self):
        from viur.core.modules.user import Status

        source = self.create_account("source@example.com", ["user"], otp_app_secret="SOURCE-OTP")
        self.module.clone(source, name="copy@example.com", password=NEW_PASSWORD, status=Status.ACTIVE, roles=["user"])

        self.module.render.editSuccess.assert_called_once()
        clone = self.stored_by_name("copy@example.com")
        self.assert_password(clone, NEW_PASSWORD)
        self.assertFalse(clone.get("otp_app_secret"))
        self.assert_password(self.stored(source), PASSWORD)

    def test_cannot_take_over_or_kick_root_account_when_trigger_is_opened(self):
        from viur.core import errors

        # A project grants trigger_* to the role admin through the custom actions.
        self.module.adminInfo = lambda: {"customActions": {
            "trigger_takeover": {"access": ["user-edit"]}, "trigger_kick": {"access": ["user-edit"]},
        }}
        self.module.authenticateUser = mock.Mock()

        for action in ("takeover", "kick"):
            with self.subTest(action=action), self.assertRaises(errors.Unauthorized):
                self.module.trigger(action, self.root)

        self.module.authenticateUser.assert_not_called()
        self.kill_sessions.assert_not_called()

    def test_kicks_other_account_when_trigger_is_opened(self):
        self.module.adminInfo = lambda: {"customActions": {"trigger_kick": {"access": ["user-edit"]}}}
        self.module.trigger("kick", self.other)
        self.kill_sessions.assert_called_once_with(self.other)

    def test_add_cannot_set_roles_or_access(self):
        self.module.add(
            name="new@example.com", password=NEW_PASSWORD, roles=["admin"], access=["root"], status=10,
        )

        self.module.render.addSuccess.assert_called_once()
        added = self.stored_by_name("new@example.com")
        self.assertEqual(added["roles"], ["custom"])
        self.assertEqual(added["access"], [])


class TestUserAdminAsIsAdmin(TestNonRootUserAdmin):
    """
    The same account, with a project that extends the hook is_admin to the role admin, so it may manage other
    users: status, roles, access rights, credentials. The rank boundary stays at "root" in the access rights.
    """

    def setUp(self):
        super().setUp()
        self.module.is_admin = lambda skel: bool(skel and {"root", "admin"} & set(skel["access"] or ()))

    def assert_root_is_refused(self, key, **values):
        from viur.core import errors

        before = copy.deepcopy(self.stored(key))
        with self.assertRaises(errors.Forbidden):
            self.module.edit(key, **values)
        self.assertEqual(self.stored(key), before)

    def test_clone_of_other_account_gets_the_presets_of_add(self):
        from viur.core.modules.user import Status

        # is_admin unlocks status, roles and access on add, so a clone takes them from the source or as sent.
        source = self.create_account("source@example.com", ["admin"])
        before = copy.deepcopy(self.stored(source))
        self.module.clone(
            source, name="copy@example.com", password=NEW_PASSWORD, status=Status.DISABLED, roles=["admin"],
        )

        self.module.render.editSuccess.assert_called_once()
        clone = self.stored_by_name("copy@example.com")
        self.assertEqual(clone["status"], Status.DISABLED)
        self.assertEqual(clone["roles"], ["admin"])
        self.assertEqual(sorted(clone["access"]), sorted(before["access"]))
        self.assertEqual(self.stored(source), before)

    def test_roles_and_credentials_of_other_account_are_kept(self):
        # Overridden: an admin sets roles and credentials of other (non-root) accounts.
        self.module.edit(self.other, roles=["admin"], password=NEW_PASSWORD, otp_app_secret="NEW-OTP")

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(self.other)
        self.assertEqual(stored["roles"], ["admin"])
        self.assertIn("user-edit", stored["access"])
        self.assert_password(stored, NEW_PASSWORD)
        self.assertEqual(stored["otp_app_secret"], "NEW-OTP")

    def test_credentials_stay_locked_when_a_project_requires_the_password_on_edit(self):
        # Overridden: for an admin, the credentials of other accounts are open anyway.
        edit_skel = self.module.editSkel

        def edit_skel_with_required_password(*args, **kwargs):
            skel = edit_skel(*args, **kwargs)
            skel.password.required = True
            return skel

        self.module.editSkel = edit_skel_with_required_password
        self.module.edit(self.other, password=NEW_PASSWORD, otp_app_secret="NEW-OTP")

        self.module.render.editSuccess.assert_called_once()
        self.assert_password(self.stored(self.other), NEW_PASSWORD)
        self.assertEqual(self.stored(self.other)["otp_app_secret"], "NEW-OTP")

    def test_own_roles_and_access_are_kept(self):
        # Overridden: an admin may change the own roles, but not grant itself root.
        self.assert_root_is_refused(self.user_admin, roles=["custom"], access=["root"])

        self.module.edit("self", roles=["custom"], access=["user-view"])
        self.assertEqual(self.stored(self.user_admin)["access"], ["user-view"])

    def test_add_cannot_set_roles_or_access(self):
        # Overridden: an admin adds accounts with roles, but no root account.
        from viur.core import errors

        self.module.add(name="new@example.com", password=NEW_PASSWORD, roles=["admin"], status=10)
        self.module.render.addSuccess.assert_called_once()
        self.assertEqual(self.stored_by_name("new@example.com")["roles"], ["admin"])

        with self.assertRaises(errors.Forbidden):
            self.module.add(
                name="root2@example.com", password=NEW_PASSWORD, roles=["custom"], access=["root"], status=10,
            )
        self.assertFalse([e for e in self.db.accounts().values() if e["name"]["val"] == "root2@example.com"])

    def test_cannot_grant_root_to_other_account(self):
        self.assert_root_is_refused(self.other, roles=["custom"], access=["root", "user-view"])

    def test_cannot_grant_root_through_the_rights_of_a_role(self):
        # A project whose role admin carries root.
        role_defaults = self.module.get_role_defaults
        self.module.get_role_defaults = lambda role: role_defaults(role) | ({"root"} if role == "admin" else set())

        self.assert_root_is_refused(self.other, roles=["admin"])

    def test_sets_status_of_other_account(self):
        from viur.core.modules.user import Status

        self.module.edit(self.other, status=Status.DISABLED)

        self.module.render.editSuccess.assert_called_once()
        self.assertEqual(self.stored(self.other)["status"], Status.DISABLED)


class TestSelfRegistration(UserRankTestCase):
    """A guest registering an account through UserPassword.add."""

    def test_cannot_set_roles_or_access(self):
        from viur.core.modules.user import Status

        provider = self.module.auth_userpassword
        provider.registrationEnabled = True
        provider.registrationEmailVerificationRequired = False

        provider.add(name="guest@example.com", password=NEW_PASSWORD, roles=["admin"], access=["root"])

        self.module.render.addSuccess.assert_called_once()
        added = self.stored_by_name("guest@example.com")
        self.assertEqual(added["roles"], ["custom"])
        self.assertEqual(added["access"], [])
        self.assertEqual(added["status"], Status.WAITING_FOR_ADMIN_VERIFICATION)
        self.assert_password(added, NEW_PASSWORD)


class TestRoot(UserRankTestCase):
    """root keeps full control."""

    def setUp(self):
        super().setUp()
        self.login(self.root)

    def test_edits_credentials_of_another_root_account(self):
        other_root = self.create_account("root2@example.com", ["custom"], access=["root"])
        self.module.edit(other_root, password=NEW_PASSWORD, otp_app_secret="NEW-OTP")

        self.module.render.editSuccess.assert_called_once()
        stored = self.stored(other_root)
        self.assert_password(stored, NEW_PASSWORD)
        self.assertEqual(stored["otp_app_secret"], "NEW-OTP")

    def test_sets_roles_which_grant_access_rights(self):
        self.module.edit(self.other, roles=["admin"])

        self.module.render.editSuccess.assert_called_once()
        self.assertIn("user-edit", self.stored(self.other)["access"])

    def test_deletes_another_root_account(self):
        other_root = self.create_account("root2@example.com", ["custom"], access=["root"])
        self.module.delete(other_root)
        self.assertNotIn(other_root, self.db.accounts())

    def test_clone_takes_status_and_roles_as_sent(self):
        from viur.core.modules.user import Status

        # A clone reads the client data without amending, so the required status and roles are sent along.
        self.module.clone(
            self.user_admin, name="copy@example.com", password=NEW_PASSWORD, status=Status.ACTIVE, roles=["admin"],
        )

        self.module.render.editSuccess.assert_called_once()
        clone = self.stored_by_name("copy@example.com")
        self.assertEqual(clone["status"], Status.ACTIVE)
        self.assertEqual(clone["roles"], ["admin"])
        self.assertIn("user-edit", clone["access"])

    def test_grants_root_to_another_account(self):
        self.module.edit(self.other, roles=["custom"], access=["root"])

        self.module.render.editSuccess.assert_called_once()
        self.assertEqual(self.stored(self.other)["access"], ["root"])

    def test_takes_over_another_root_account(self):
        other_root = self.create_account("root2@example.com", ["custom"], access=["root"])
        self.module.authenticateUser = mock.Mock()
        self.module.trigger("takeover", other_root)
        self.module.authenticateUser.assert_called_once_with(other_root)

    def test_add_sets_roles_which_grant_access_rights(self):
        self.module.add(name="new@example.com", password=NEW_PASSWORD, roles=["admin"], status=10)

        self.module.render.addSuccess.assert_called_once()
        added = self.stored_by_name("new@example.com")
        self.assertEqual(added["roles"], ["admin"])
        self.assertIn("user-edit", added["access"])


class TestIsRoot(ViURTestCase):
    """is_root is the rank boundary; the default is_admin and can_manage follow it."""

    def setUp(self):
        super().setUp()
        from viur.core.modules.user import User
        self.module = User.__new__(User)  # the checks need no module setup

    def test_is_root(self):
        self.assertTrue(self.module.is_root({"access": ["root", "admin"]}))
        self.assertFalse(self.module.is_root({"access": ["admin"]}))
        self.assertFalse(self.module.is_root({"access": None}))
        self.assertIsNone(self.module.is_root({}))
        self.assertIsNone(self.module.is_root(None))

    def test_default_is_admin_follows_is_root(self):
        self.assertTrue(self.module.is_admin({"access": ["root"]}))
        self.assertFalse(self.module.is_admin({"access": ["admin"]}))
        self.assertFalse(self.module.is_admin({"access": None}))
        self.assertIsNone(self.module.is_admin({}))

        self.module.is_root = lambda skel: "superuser" in (skel["access"] or ())
        self.assertTrue(self.module.is_admin({"access": ["superuser"]}))

    def test_can_manage(self):
        from viur.core import current
        root, admin = {"access": ["root"]}, {"access": ["admin", "user-edit"]}

        current.user.set(admin)
        self.assertTrue(self.module.can_manage(admin))
        self.assertFalse(self.module.can_manage(root))

        current.user.set(root)
        self.assertTrue(self.module.can_manage(admin))
        self.assertTrue(self.module.can_manage(root))

        current.user.set(None)
        self.assertIs(False, self.module.can_manage(root))
