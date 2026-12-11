"""Tests for TimeBasedOTP.updateTimeDrift, which stores the clock drift of a hardware token at the account."""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from abstract import ViURTestCase  # noqa: E402


class TestUpdateTimeDrift(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import bones, db, skeleton  # noqa: F401  (import order)
        from viur.core.modules.translation import TranslationSkel
        from viur.core.modules.user import TimeBasedOTP
        from viur.core.skeleton import tasks

        # Any skeleton carrying the bones of TimeBasedOTP will do as the account; like UserSkel, it gets them added.
        bone_map = TranslationSkel.__boneMap__
        self.addCleanup(setattr, TranslationSkel, "__boneMap__", bone_map)
        for name in ("otp_serial", "otp_secret", "otp_timedrift"):
            self.addCleanup(delattr, TranslationSkel, name)
        TimeBasedOTP.patch_user_skel(TranslationSkel)
        TranslationSkel.__boneMap__ = skeleton.MetaBaseSkel.generate_bonemap(TranslationSkel)

        self.key = db.Key(TranslationSkel.kindName, "account")
        self.stored = db.Entity(self.key)
        self.stored |= {"name": "account", "otp_timedrift": 0.0}

        for patch in (
            mock.patch.object(db, "get", side_effect=lambda key: self.stored if key == self.key else None),
            mock.patch.object(db, "put", side_effect=self.put),
            mock.patch.object(db, "run_in_transaction", side_effect=lambda func, *args: func(*args)),
            mock.patch.object(db, "is_in_transaction", return_value=True),
            mock.patch.object(tasks, "update_relations"),
        ):
            self.enterContext(patch)

        self.otp = object.__new__(TimeBasedOTP)
        self.otp._user_module = mock.Mock(baseSkel=TranslationSkel)

    def put(self, entity):
        if entity.key == self.key:
            self.stored = entity

    def test_adds_a_tenth_of_the_drift(self):
        self.otp.updateTimeDrift(self.key, 3)
        self.assertAlmostEqual(self.stored["otp_timedrift"], 0.3)

    def test_change_is_limited(self):
        self.otp.updateTimeDrift(self.key, -10)
        self.assertAlmostEqual(self.stored["otp_timedrift"], -0.3)
