"""
Datastore transport layer: the process-wide client and the CRUD helpers.

**Named database and namespace**

The datastore client (:data:`__client__`) is built once at import time and
kept for the whole process lifetime. Its target database and namespace come
from :attr:`conf.db.name <viur.core.config.Database.name>` and
:attr:`conf.db.namespace <viur.core.config.Database.namespace>`, which are sourced
from the ``VIUR_DB_NAME`` / ``VIUR_DB_NAMESPACE`` environment variables. Both
default to ``None`` — the standard ``(default)`` database and empty namespace —
so existing deployments are unaffected.

Because the client is created from the environment at import time, the target
cannot be retargeted at runtime: a single process always talks to exactly one
database. :class:`~viur.core.db.types.Key` objects inherit that database and
namespace from the client, keeping every request on the configured target.

The legacy urlsafe key encoding (App Engine "Reference") predates named
databases and only supports the default one. Therefore
:meth:`Key.to_legacy_urlsafe <viur.core.db.types.Key.to_legacy_urlsafe>`
encodes a database-less copy of the key, and the client's database is restored
on decoding — unambiguous precisely because the process is bound to a single
database.
"""
from __future__ import annotations

import contextvars
import itertools
import logging
import time
import typing as t

from deprecated.sphinx import deprecated
from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud import datastore, exceptions
from google.cloud.datastore_v1.types import datastore as _datastore_pb2

from .overrides import entity_from_protobuf, key_from_protobuf
from .types import KEY_SPECIAL_PROPERTY, Entity, Key, QueryDefinition, SortOrder, current_db_access_log
from . import cache
from viur.core.config import conf

# patching our key and entity classes
datastore.helpers.key_from_protobuf = key_from_protobuf
datastore.helpers.entity_from_protobuf = entity_from_protobuf

# Built once at import, kept for the process lifetime — so db/namespace have to
# come from env (via conf.db); nothing can retarget the client afterwards.
# Both default to None, which is the same as datastore.Client(): no change for
# default deployments.
__client__ = datastore.Client(database=conf.db.name, namespace=conf.db.namespace)

_transaction_outdated: contextvars.ContextVar[list[t.Union[Entity, Key]] | None] = contextvars.ContextVar(
    "Transaction-outdated-entities", default=None
)
"""Entities and keys the transaction running in this context has outdated.

The cache cannot be updated while a transaction is open -- the write is not
committed yet and may still roll back -- so :func:`put` and :func:`delete`
record what they touched here and :func:`run_in_transaction` invalidates those
entries once the transaction is over.
"""


def _mark_as_outdated(data: t.Union[Entity, Key, t.Iterable[t.Union[Entity, Key]]]) -> None:
    """Record entities/keys whose cache entry a running transaction outdates."""
    if (outdated := _transaction_outdated.get()) is None:
        return  # no transaction in this context, the caller updates the cache itself

    outdated.extend(data if isinstance(data, (list, set, tuple)) else [data])


def _invalidate_outdated(outdated: list[t.Union[Entity, Key]]) -> None:
    """Drop everything a finished transaction outdated from the cache.

    The keys are read *after* the transaction, so entities written with a
    partial key carry their final, datastore-assigned key by now.
    """
    keys = [entry.key if isinstance(entry, Entity) else entry for entry in outdated]
    if keys := [key for key in keys if key is not None and not key.is_partial]:
        cache.delete(keys)


MAX_LOOKUP_KEYS: t.Final[int] = 1000
"""Maximum number of keys the datastore accepts for a single Lookup operation.

Unlike a Lookup, a Commit has no comparable cap on the number of mutations - it is bounded by
the 10 MiB request size instead. :func:`put` and :func:`delete` therefore stay a single commit
of whatever they are handed, which keeps them atomic.
"""


def allocate_ids(kind_name: str, num_ids: int = 1, retry=None, timeout=None) -> list[Key]:
    if type(kind_name) is not str:
        raise TypeError("kind_name must be a string")
    return __client__.allocate_ids(Key(kind_name), num_ids, retry, timeout)


@deprecated(version="3.8.0", reason="Use 'db.allocate_ids' instead")
def AllocateIDs(kind_name):
    """
    Allocates a new, free unique id for a given kind_name.
    """
    if isinstance(kind_name, Key):  # so ein Murks...
        kind_name = kind_name.kind

    return allocate_ids(kind_name)[0]


def get(keys: t.Union[Key, t.Iterable[Key]]) -> t.Union[list[Entity], Entity, None]:
    """
    Retrieves an entity (or a list thereof) from datastore.
    If only a single key has been given we'll return the entity or none in case the key has not been found,
    otherwise a list of all entities that have been looked up (which may be empty)
    :param keys: A datastore key (or a list thereof) to lookup
    :return: The entity (or None if it has not been found), or a list of entities.
    """
    _write_to_access_log(keys)

    is_multiple = isinstance(keys, (list, set, tuple))
    key_list = list(keys) if is_multiple else [keys]

    # Serve whatever we can from the cache, indexed by its stringified key.
    entities_by_key = {str(entity.key): entity for entity in cache.get(key_list)}

    # Fetch the keys that were not cached and write them back into the cache
    missing = [key for key in key_list if str(key) not in entities_by_key]
    if missing:
        # A Lookup accepts at most MAX_LOOKUP_KEYS keys, so ask in chunks and merge the answers
        fetched = []
        for chunk in itertools.batched(missing, MAX_LOOKUP_KEYS):
            fetched.extend(__client__.get_multi(list(chunk)))
        if fetched:
            cache.put(fetched)
        for entity in fetched:
            entities_by_key[str(entity.key)] = entity

    # Reassemble in the original key order, dropping keys that were not found
    result = [entities_by_key[str(key)] for key in key_list if str(key) in entities_by_key]

    if conf.debug.trace_queries:
        logging.info(f"db.get: {len(result)}/{len(key_list)} entities found")

    if is_multiple:
        return result
    return result[0] if result else None



@deprecated(version="3.8.0", reason="Use 'db.get' instead")
def Get(keys: t.Union[Key, t.List[Key]]) -> t.Union[t.List[Entity], Entity, None]:
    return get(keys)


def put(entities: t.Union[Entity, t.List[Entity]], *, create: bool = True, update: bool = True):
    """
    Save an entity in the Cloud Datastore.
    Also ensures that no string-key with a digit-only name can be used.

    A list of entities is written in one commit and therefore atomically, however long it is.

    By default, an entity is created or replaced (``upsert``). With ``create=False``, only entities that already
    exist are replaced (``update``); with ``update=False``, only entities that don't exist yet are created
    (``insert``). If one entity of a list fails this, none of them is written.

    :param entities: The entities to be saved to the datastore.
    :param create: Whether entities that don't exist yet may be created.
    :param update: Whether entities that already exist may be replaced.
    :raises ValueError: If both *create* and *update* are False, or *create* is False for an entity with a partial key.
    :raises NotFound: If *create* is False and an entity does not exist.
    :raises AlreadyExists: If *update* is False and an entity already exists.
    """
    if not (create and update):
        return _put_restricted(entities, create=create, update=update)

    _write_to_access_log(entities)

    # Cache only after the datastore accepted the write: a failed write must not
    # leave a value in the cache that was never persisted. The datastore also
    # completes partial keys during the write, so caching afterwards stores the
    # entity under its final key.
    if isinstance(entities, Entity):
        res = __client__.put(entities)
        if conf.debug.trace_queries:
            logging.info(f"db.put: saved {entities.key}")
    else:
        res = __client__.put_multi(entities=entities)
        if conf.debug.trace_queries:
            logging.info(f"db.put: saved {len(entities)} entities")

    # Inside a transaction cache.put() is a no-op (nothing is committed yet), so
    # remember the entities and let run_in_transaction() invalidate them afterwards.
    _mark_as_outdated(entities)
    cache.put(entities)
    return res


class _MutationBatch(datastore.Batch):
    """
    A batch that writes entities with a complete key as ``insert`` or ``update`` mutation instead of ``upsert``.

    google-cloud-datastore has no public way to choose the mutation, so this overrides the private method that creates
    it; tests/test_db_put_modes.py checks that it still takes effect.
    """

    def __init__(self, client: datastore.Client, operation: t.Literal["insert", "update"]):
        super().__init__(client)
        self._operation = operation

    def _add_complete_key_entity_pb(self):
        mutation = _datastore_pb2.Mutation()
        self._mutations.append(mutation)
        return getattr(mutation, self._operation)


def _write_mutations(entities: list[Entity], operation: t.Literal["insert", "update"]) -> None:
    """Writes *entities* in one commit as *operation* mutations; the datastore rejects the commit as a whole."""
    batch = _MutationBatch(__client__, operation)
    batch.begin()
    for entity in entities:
        batch.put(entity)
    batch.commit()


def _put_restricted(entities: t.Union[Entity, t.List[Entity]], *, create: bool, update: bool) -> None:
    """The part of :func:`put` for ``insert`` (``update=False``) and ``update`` (``create=False``)."""
    if not (create or update):
        raise ValueError("put() needs at least one of create and update")

    entity_list = [entities] if isinstance(entities, Entity) else list(entities)
    if not create and any(entity.key.is_partial for entity in entity_list):
        raise ValueError("An entity with a partial key can only be created")

    if __client__.current_transaction:
        # The transaction sends its mutations only on commit. Check here, so the caller gets the error right away;
        # the lookup goes through the transaction (not the cache), so the check is part of it.
        existing = {
            str(entity.key)
            for entity in __client__.get_multi([entity.key for entity in entity_list if not entity.key.is_partial])
        }
        for entity in entity_list:
            if not create and str(entity.key) not in existing:
                raise NotFound(f"{entity.key} does not exist")
            if not update and str(entity.key) in existing:
                raise AlreadyExists(f"{entity.key} already exists")

        put(entities)
        return

    _write_to_access_log(entities)
    try:
        _write_mutations(entity_list, "update" if not create else "insert")
    finally:
        # Drop the cache entries instead of writing them: a delete running between this write and a cache write
        # would otherwise be undone in the cache.
        cache.delete([entity.key for entity in entity_list if not entity.key.is_partial])

    if conf.debug.trace_queries:
        logging.info(f"db.put: {'updated' if not create else 'inserted'} {len(entity_list)} entities")


@deprecated(version="3.8.0", reason="Use 'db.put' instead")
def Put(entities: t.Union[Entity, t.List[Entity]]) -> t.Union[Entity, None]:
    return put(entities)


def delete(keys: t.Union[Entity, t.Iterable[Entity], Key, t.Iterable[Key]]):
    """
    Deletes the entities with the given key(s) from the datastore.

    A list of keys is deleted in one commit and therefore atomically, however long it is.

    :param keys: A Key (or a t.List of Keys) to delete
    """

    _write_to_access_log(keys)
    # Invalidate right away, and again once a surrounding transaction has finished:
    # until then a concurrent read could pull the still-current value back in.
    _mark_as_outdated(keys)
    cache.delete(keys)
    if not isinstance(keys, (set, list, tuple)):
        res = __client__.delete(keys)
        if conf.debug.trace_queries:
            logging.info(f"db.delete: deleted {keys}")
        return res


    res = __client__.delete_multi(keys)
    if conf.debug.trace_queries:
        logging.info(f"db.delete: deleted {len(keys)} keys")
    return res


@deprecated(version="3.8.0", reason="Use 'db.delete' instead")
def Delete(keys: t.Union[Entity, t.List[Entity], Key, t.List[Key]]):
    return delete(keys)


def run_in_transaction(func: t.Callable, *args, **kwargs) -> t.Any:
    """
    Runs the function given in :param:callee inside a transaction.
    Inside a transaction it's guaranteed that
    - either all or no changes are written to the datastore
    - no other transaction is currently reading/writing the entities accessed

    See (transactions)[https://cloud.google.com/datastore/docs/concepts/cloud-datastore-transactions] for more
    information.

    ..Warning: The datastore may produce unexpected results if an entity that have been written inside a transaction
        is read (or returned in a query) again. In this case you will the the *old* state of that entity. Keep that
        in mind if wrapping functions to run in a transaction that may have not been designed to handle this case.
    :param func: The function that will be run inside a transaction
    :param args: All args will be passed into the callee
    :param kwargs: All kwargs will be passed into the callee
    :return: Whatever the callee function returned
    :raises RuntimeError: If the maximum transaction retries exceeded
    """
    if __client__.current_transaction:
        # Nested call: the outermost one owns the cache invalidation.
        return func(*args, **kwargs)

    token = _transaction_outdated.set([])
    try:
        for i in range(conf.db.transaction_attempts):
            try:
                with __client__.transaction():
                    res = func(*args, **kwargs)
                    break

            except AlreadyExists:
                raise  # put(update=False) of an existing entity: an error of the caller, not a conflict to retry

            except exceptions.Conflict:
                if i + 1 >= conf.db.transaction_attempts:
                    # Last attempt failed: raise right away instead of sleeping first.
                    raise RuntimeError("Maximum transaction retries exceeded")

                logging.error(f"Transaction failed with a conflict, trying again in {2 ** i} seconds")
                time.sleep(2 ** i)
                continue

        else:
            raise RuntimeError("Maximum transaction retries exceeded")

    finally:
        # Also invalidate when the transaction failed: a retry may have written
        # before the conflict, and one invalidation too many only costs a lookup.
        outdated = _transaction_outdated.get()
        _transaction_outdated.reset(token)
        if outdated:
            _invalidate_outdated(outdated)

    return res


@deprecated(version="3.8.0", reason="Use 'db.run_in_transaction' instead")
def RunInTransaction(callee: t.Callable, *args, **kwargs) -> t.Any:
    return run_in_transaction(callee, *args, **kwargs)


NATIVE_FILTER_OPERATORS = frozenset({"IN", "!=", "NOT_IN"})
"""Operators the Datastore evaluates natively; their value goes into a single PropertyFilter, unsplit."""


def _normalize_filter_value(op: str, value: t.Any) -> t.Any:
    """
        google-cloud-datastore only encodes a ``list`` as array value, any other collection raises
        ``ValueError: Unknown protobuf attr type``. Convert tuples and sets for the array operators.
        The order of a set is kept as it is; IN and NOT_IN don't depend on it.
    """
    if op in ("IN", "NOT_IN") and isinstance(value, (tuple, set, frozenset)):
        return list(value)

    return value


def _build_property_filters(key: str, op: str, value: t.Any) -> list[datastore.query.BaseFilter]:
    """
        Build the filters for one entry of :attr:`QueryDefinition.filters`.

        Native operators result in exactly one filter; any other operator with a list value
        results in one filter per element (multi equal filters).

        ``__key__ IN`` is the exception: google-cloud-datastore before 2.27.2 accepts only a
        single :class:`Key` as value of a ``__key__`` filter (``PropertyFilter.__init__``), so the
        key list becomes an :class:`~google.cloud.datastore.query.Or` of ``__key__ =`` filters,
        which works with every version.
    """
    if key == KEY_SPECIAL_PROPERTY and op == "IN":
        return [datastore.query.Or([
            datastore.query.PropertyFilter(key, "=", val)
            for val in _normalize_filter_value(op, value)
        ])]

    if op in NATIVE_FILTER_OPERATORS:
        return [datastore.query.PropertyFilter(key, op, _normalize_filter_value(op, value))]

    if not isinstance(value, list):
        value = [value]

    return [datastore.query.PropertyFilter(key, op, val) for val in value]


def _build_or_filter(or_group: list[tuple[str, t.Any]]) -> datastore.query.Or:
    """
        Build the Or composite filter for one entry of :attr:`QueryDefinition.or_filters`.
    """
    or_conditions = []
    for filter_str, value in or_group:
        key, op = filter_str.split(" ", 1)
        or_conditions.append(datastore.query.PropertyFilter(key, op, _normalize_filter_value(op, value)))

    return datastore.query.Or(or_conditions)


def count(kind: str = None, up_to=2 ** 31 - 1, queryDefinition: QueryDefinition = None) -> int:
    if not kind:
        kind = queryDefinition.kind

    query = __client__.query(kind=kind)
    if queryDefinition and queryDefinition.filters:
        for k, v in queryDefinition.filters.items():
            key, op = k.split(" ")
            for f in _build_property_filters(key, op, v):
                query.add_filter(filter=f)

    if queryDefinition and queryDefinition.or_filters:
        for or_group in queryDefinition.or_filters:
            query.add_filter(filter=_build_or_filter(or_group))

    aggregation_query = __client__.aggregation_query(query)

    result = aggregation_query.count(alias="total").fetch(limit=up_to)
    return list(result)[0][0].value


@deprecated(version="3.8.0", reason="Use 'db.count' instead")
def Count(kind: str = None, up_to=2 ** 31 - 1, queryDefinition: QueryDefinition = None) -> int:
    return count(kind, up_to, queryDefinition)


def run_single_filter(query: QueryDefinition, limit: int, keys_only: bool) -> t.List[Entity | Key]:
    """
        Internal helper function that runs a single query definition on the datastore and returns a list of
        entities found.
        :param query: The querydefinition (filters, orders, distinct etc.) to run against the datastore
        :param limit: How many results should at most be returned
        :return: The first *limit* entities that matches this query
    """

    qry = __client__.query(kind=query.kind)
    startCursor = None
    endCursor = None
    hasInvertedOrderings = None
    if conf.debug.trace_queries:
        logging.info(f"Running query: {query}")

    if query:
        if query.filters:
            for k, v in query.filters.items():
                key, op = k.split(" ")
                for f in _build_property_filters(key, op, v):
                    qry.add_filter(filter=f)

        if query.or_filters:
            for or_group in query.or_filters:
                qry.add_filter(filter=_build_or_filter(or_group))

        if query.orders:
            hasInvertedOrderings = any(
                order.order in (SortOrder.InvertedAscending, SortOrder.InvertedDescending)
                for order in query.orders
            )
            qry.order = [
                order.name if order.order in (SortOrder.Ascending, SortOrder.InvertedDescending) else f"-{order.name}"
                for order in query.orders
            ]

        if query.distinct:
            qry.distinct_on = query.distinct

        startCursor = query.startCursor
        endCursor = query.endCursor
    if keys_only:
        qry.keys_only()
    qryRes = qry.fetch(limit=limit, start_cursor=startCursor, end_cursor=endCursor)
    res = list(qryRes)
    query.currentCursor = qryRes.next_page_token
    if hasInvertedOrderings:
        res.reverse()

    if conf.debug.trace_queries:
        distinct_on = f" distinct on {query.distinct}" if query.distinct else ""
        logging.debug(
            f"Queried {query.kind} with filter {query.filters} and orders {query.orders}{distinct_on}."
            f" Returned {len(res)} results"
        )

    return res


@deprecated(version="3.8.0", reason="Use 'run_single_filter' instead")
def runSingleFilter(query: QueryDefinition, limit: int) -> t.List[Entity]:
    run_single_filter(query, limit)


# helper function for access log
def _write_to_access_log(data: t.Union[Key, list[Key], Entity, list[Entity]]) -> None:
    if not conf.db.create_access_log:
        return
    access_log = current_db_access_log.get()
    if not isinstance(access_log, set):
        return  # access log not exist
    if not data:
        return
    if isinstance(data, Entity):
        access_log.add(data.key)
    elif isinstance(data, Key):
        access_log.add(data)
    else:
        for entry in data:
            if isinstance(entry, Entity):
                access_log.add(entry.key)
            elif isinstance(entry, Key):
                access_log.add(entry)


__all__ = [allocate_ids, delete, get, put, run_in_transaction, count]
