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

    def test_given_back_attempt_frees_the_quota(self):
        from viur.core import errors

        for _ in range(2):
            self.limit.decrementQuota(key="account-1")
        counter = self.limit.decrementQuota(key="account-1")
        with self.assertRaises(errors.TooManyRequests):
            self.limit.assertQuotaIsAvailable(False, key="account-1")

        self.limit.incrementQuota(counter)
        self.assertTrue(self.limit.isQuotaAvailable(key="account-1"))

    def test_attempt_is_given_back_to_its_period(self):
        from viur.core import db

        counter = self.limit.decrementQuota(key="account-1")
        # the period changed between counting and giving back
        with mock.patch.object(self.limit, "_getCurrentTimeKey", return_value="later"):
            self.limit.incrementQuota(counter)

        self.assertEqual(self.entities[db.Key(self.limit.rateLimitKind, counter)]["value"], 0)
        self.assertEqual(len(self.entities), 1)

    def test_quota_is_never_given_back_below_zero(self):
        from viur.core import db

        counter = self.limit.decrementQuota(key="account-1")
        self.limit.incrementQuota(counter)
        self.limit.incrementQuota(counter)
        self.limit.incrementQuota("test-unknown-counter")

        self.assertEqual(self.entities[db.Key(self.limit.rateLimitKind, counter)]["value"], 0)
        self.assertEqual(len(self.entities), 1)

    def test_retry_after_and_message_name_the_time_span(self):
        from viur.core import current, errors

        request = mock.MagicMock()
        request.response.headers = {}
        current.request.set(request)
        for _ in range(3):
            self.limit.decrementQuota(key="account-1")

        with self.assertRaises(errors.TooManyRequests) as ctx:
            self.limit.assertQuotaIsAvailable(key="account-1")

        self.assertEqual(request.response.headers["Retry-After"], str(15 * 60))
        self.assertIn("2 requests allowed per 15 minute(s)", ctx.exception.descr)
