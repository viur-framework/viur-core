"""Tests for RateLimit with an explicit key instead of the IP or the current user."""
from unittest import mock

from abstract import ViURTestCase


class TestRateLimitKey(ViURTestCase):
    def setUp(self):
        super().setUp()
        from viur.core import ratelimit

        self.entities = {}
        db = ratelimit.db
        for patch in (
            mock.patch.object(db, "get", side_effect=self.get),
            mock.patch.object(db, "put", side_effect=lambda entity: self.entities.__setitem__(entity.key, entity)),
            mock.patch.object(db, "run_in_transaction", side_effect=lambda func, *args: func(*args)),
        ):
            self.enterContext(patch)

        self.limit = ratelimit.RateLimit("test", 2, 15, "user")
        self.enterContext(mock.patch.object(self.limit, "_getEndpointKey", side_effect=AssertionError("not used")))

    def get(self, key):
        if isinstance(key, list):
            return [self.entities.get(k) for k in key]
        return self.entities.get(key)

    def test_counts_per_key(self):
        from viur.core import errors

        for _ in range(2):
            self.limit.decrementQuota(key="account-1")
            self.assertTrue(self.limit.assertQuotaIsAvailable(False, key="account-1"))

        self.limit.decrementQuota(key="account-1")
        with self.assertRaises(errors.TooManyRequests):
            self.limit.assertQuotaIsAvailable(False, key="account-1")

        self.assertTrue(self.limit.isQuotaAvailable(key="account-2"))
