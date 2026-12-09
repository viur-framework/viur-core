"""
Tests for db.put with create and update: upsert (default), update (create=False) and insert (update=False).
"""
import contextlib
from unittest import mock

from abstract import ViURTestCase


class TestPutModes(ViURTestCase):

    def setUp(self):
        super().setUp()
        from viur.core import db
        from viur.core.db import transport
        self.db = db
        self.transport = transport
        self.entity = db.Entity(db.Key("test_put_modes", "entry"))
        self.entity["value"] = 1

    def test_create_and_update_false_is_rejected(self):
        with self.assertRaises(ValueError):
            self.db.put(self.entity, create=False, update=False)

    def test_update_of_a_partial_key_is_rejected(self):
        entity = self.db.Entity(self.db.Key("test_put_modes"))
        with self.assertRaises(ValueError):
            self.db.put(entity, create=False)

    def _operations(self, operation=None):
        """The mutations a batch builds for self.entity, without sending them."""
        from google.cloud import datastore
        batch = self.transport._MutationBatch(self.transport.__client__, operation) if operation \
            else datastore.Batch(self.transport.__client__)
        batch.begin()
        batch.put(self.entity)
        return [mutation._pb.WhichOneof("operation") for mutation in batch.mutations]

    def test_mutation_batch_sends_update_and_insert(self):
        # Relies on a private method of google-cloud-datastore; fails if a new version no longer calls it.
        self.assertEqual(["upsert"], self._operations())
        self.assertEqual(["update"], self._operations("update"))
        self.assertEqual(["insert"], self._operations("insert"))

    def _put_outside_transaction(self, error=None, **kwargs):
        client = mock.Mock(current_transaction=None)
        with mock.patch.object(self.transport, "__client__", client), \
                mock.patch.object(self.transport, "_write_mutations", side_effect=error) as write, \
                mock.patch.object(self.transport.cache, "delete") as cache_delete, \
                mock.patch.object(self.transport.cache, "put") as cache_put:
            try:
                self.db.put(self.entity, **kwargs)
            finally:
                cache_put.assert_not_called()
                cache_delete.assert_called_once_with([self.entity.key])
        client.put.assert_not_called()
        return write

    def test_update_writes_an_update_mutation(self):
        write = self._put_outside_transaction(create=False)
        write.assert_called_once_with([self.entity], "update")

    def test_insert_writes_an_insert_mutation(self):
        write = self._put_outside_transaction(update=False)
        write.assert_called_once_with([self.entity], "insert")

    def test_update_of_a_missing_entity_raises_and_drops_the_cache_entry(self):
        with self.assertRaises(self.db.NotFound):
            self._put_outside_transaction(self.db.NotFound("gone"), create=False)

    def test_insert_of_an_existing_entity_raises(self):
        with self.assertRaises(self.db.AlreadyExists):
            self._put_outside_transaction(self.db.AlreadyExists("exists"), update=False)

    def _put_in_transaction(self, stored: bool, **kwargs):
        client = mock.Mock(current_transaction=object())
        client.get_multi.return_value = [self.entity] if stored else []
        with mock.patch.object(self.transport, "__client__", client), \
                mock.patch.object(self.transport, "_write_mutations") as write, \
                mock.patch.object(self.transport.cache, "get", return_value=[]) as cache_get, \
                mock.patch.object(self.transport.cache, "put"):
            self.db.put(self.entity, **kwargs)
        write.assert_not_called()  # the transaction writes on commit
        cache_get.assert_not_called()  # the check reads through the transaction, not from the cache
        return client

    def test_update_in_a_transaction(self):
        client = self._put_in_transaction(stored=True, create=False)
        client.put.assert_called_once_with(self.entity)

        with self.assertRaises(self.db.NotFound):
            self._put_in_transaction(stored=False, create=False)

    def test_insert_in_a_transaction(self):
        client = self._put_in_transaction(stored=False, update=False)
        client.put.assert_called_once_with(self.entity)

        with self.assertRaises(self.db.AlreadyExists):
            self._put_in_transaction(stored=True, update=False)

    def test_transaction_is_not_retried_on_already_exists(self):
        client = mock.Mock(current_transaction=None)
        client.transaction.side_effect = contextlib.nullcontext
        func = mock.Mock(side_effect=self.db.AlreadyExists("exists"))
        with mock.patch.object(self.transport, "__client__", client), \
                mock.patch.object(self.transport.time, "sleep") as sleep:
            with self.assertRaises(self.db.AlreadyExists):
                self.db.run_in_transaction(func)
        func.assert_called_once()
        sleep.assert_not_called()
