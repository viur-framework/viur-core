from abstract import ViURTestCase


class TestHistoryKeepsCredentialsOut(ViURTestCase):
    """
    A secret just set by the client must not get into `dump()`, and with it into the history and the response of
    add and edit. A stored secret is never read back (`CredentialBone.unserialize`), so only the new value matters.
    """

    SECRET = "api-key-very-secret"

    def _skel(self, secret: str | None = None):
        from viur.core import db
        from viur.core.bones import CredentialBone, KeyBone, StringBone
        from viur.core.skeleton import RelSkel

        # A RelSkel with a key, as a Skeleton must be defined in conf.skeleton_search_path.
        class HistoryProbeSkel(RelSkel):
            kindName = "test_history_probe"
            key = KeyBone()
            name = StringBone()
            secret = CredentialBone()

        skel = HistoryProbeSkel()
        skel["key"] = db.Key(skel.kindName, "probe")
        data = {"name": "probe"} | ({"secret": secret} if secret else {})
        self.assertTrue(skel.fromClient(data), skel.errors)
        return skel

    def _history(self):
        from viur.core.modules.history import History

        # Bypass the module setup, only the entry builder is under test.
        return History.__new__(History)

    def test_dump_hides_the_secret(self):
        self.assertEqual("", self._skel(self.SECRET).dump()["secret"])

    def test_add_entry_hides_the_secret(self):
        entry = self._history().create_history_entry(
            "add", None, self._skel(self.SECRET), change_list=("name", "secret"),
        )
        self.assertNotIn(self.SECRET, str(entry))

    def test_edit_entry_hides_the_secret(self):
        # The old skeleton is read from the datastore, which never returns the secret.
        entry = self._history().create_history_entry(
            "edit", self._skel(), self._skel(self.SECRET), change_list=("secret",),
        )
        self.assertNotIn(self.SECRET, str(entry))
        self.assertEqual(("secret",), tuple(entry["changed_fields"]))  # the change itself stays visible
