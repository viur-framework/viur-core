from unittest import mock

from abstract import ViURTestCase


class TestRelationalBonePostSavedHandler(ViURTestCase):

    def test_relation_with_empty_dest_is_deleted(self):
        """A ``viur-relations`` entry stored with ``dest=None`` is corrupt and must be removed.

        Before, only a missing ``dest`` (``KeyError``) was handled; an empty one raised
        ``AttributeError`` and aborted the write of the source skeleton.
        """
        from viur.core import db
        from viur.core.bones import RelationalBone
        from viur.core.bones import relational

        bone = RelationalBone(kind="dest_kind")
        key = db.Key("src_kind", 1)
        skel = mock.MagicMock()
        skel.__getitem__.return_value = None  # the relation has no value
        skel.dbEntity = None

        corrupt = db.Entity()
        corrupt["dest"] = None
        corrupt.key = db.Key("viur-relations", 2, parent=key)

        query = mock.MagicMock()
        query.filter.return_value = query
        query.iter.return_value = [corrupt]

        with mock.patch.object(relational.db, "Query", return_value=query), \
                mock.patch.object(relational.db, "delete") as delete, \
                mock.patch.object(relational.db, "put") as put:
            bone.postSavedHandler(skel, "relation", key)

        delete.assert_called_once_with([corrupt.key])
        put.assert_not_called()


class TestRelationalBoneShortkeys(ViURTestCase):
    """A shortkey is the ``id_or_name`` of a key, passed instead of the full key."""

    def _bone(self, **kwargs):
        from viur.core.bones import RelationalBone

        bone = RelationalBone(kind="dest_kind", **kwargs)
        bone._ref_keys = {"key", "name"}
        return bone

    def _filter(self, bone, value):
        from viur.core import db
        from viur.core.bones import KeyBone

        query = mock.MagicMock()
        query.queries = db.QueryDefinition("dest_kind", {}, [])
        with mock.patch.object(bone, "_getSkels", return_value=({"key": KeyBone()}, None)):
            bone.buildDBFilter("rel", mock.MagicMock(), query, {"rel.dest.key": value})
        return query

    def test_filter_by_int_shortkey(self):
        """A numeric string from a query is an integer id."""
        from viur.core import db

        query = self._filter(self._bone(), "123")
        query.filter.assert_called_once_with("rel.dest.__key__ =", db.Key("dest_kind", 123))

    def test_filter_by_name_shortkey(self):
        from viur.core import db

        query = self._filter(self._bone(), "abc")
        query.filter.assert_called_once_with("rel.dest.__key__ =", db.Key("dest_kind", "abc"))

    def test_filter_by_full_key(self):
        from viur.core import db

        key = db.Key("dest_kind", 123)
        query = self._filter(self._bone(), key.to_legacy_urlsafe().decode())
        query.filter.assert_called_once_with("rel.dest.__key__ =", key)

    def test_filter_by_shortkey_list(self):
        from viur.core import db

        query = self._filter(self._bone(), ["1", "abc"])
        keys = [q.filters["rel.dest.__key__ ="] for q in query.queries]
        self.assertEqual(keys, [db.Key("dest_kind", 1), db.Key("dest_kind", "abc")])

    def test_from_client_keeps_deleted_relation_by_shortkey(self):
        """With ``Ignore`` consistency a stale relation is kept, also if the client sends only the shortkey."""
        from viur.core import db
        from viur.core.bones.relational import RelationalConsistency

        bone = self._bone(consistency=RelationalConsistency.Ignore)
        stale = {"dest": {"key": db.Key("dest_kind", 123)}, "rel": None}

        with mock.patch.object(bone, "createRelSkelFromKey", return_value=None), \
                mock.patch.object(bone, "iter_bone_value", return_value=[(None, None, stale)]):
            value, errors = bone.singleValueFromClient("123", mock.MagicMock(), "rel", {})

        self.assertIs(value, stale)
        self.assertEqual(errors, [])


class TestRelationalBoneUpdateLevel(ViURTestCase):
    """``update_level`` is a static :class:`RelationalUpdateLevel` or a callable deciding it per skeleton."""

    def _frozen_level(self, skel):
        from viur.core.bones.relational import RelationalUpdateLevel

        return RelationalUpdateLevel.OnValueAssignment if skel["is_frozen"] else RelationalUpdateLevel.Always

    def test_static_level(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        bone = RelationalBone(kind="dest_kind", update_level=RelationalUpdateLevel.OnRebuildSearchIndex)
        self.assertIs(bone.get_update_level({}, "relation"), RelationalUpdateLevel.OnRebuildSearchIndex)

    def test_default_level_is_always(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        self.assertIs(RelationalBone(kind="dest_kind").get_update_level({}, "relation"), RelationalUpdateLevel.Always)

    def test_callable_receives_only_declared_parameters(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        calls = []
        skel = {"is_frozen": True}

        def by_skel(skel):
            calls.append(skel)
            return self._frozen_level(skel)

        def by_bone(bone):
            calls.append(bone)
            return RelationalUpdateLevel.Always

        def by_all(name, bone, skel):
            calls.append((name, bone, skel))
            return RelationalUpdateLevel.Always

        bone = RelationalBone(kind="dest_kind", update_level=by_skel)
        self.assertIs(bone.get_update_level(skel, "relation"), RelationalUpdateLevel.OnValueAssignment)
        self.assertEqual(calls, [skel])

        bone = RelationalBone(kind="dest_kind", update_level=by_bone)
        self.assertIs(bone.get_update_level(skel, "relation"), RelationalUpdateLevel.Always)
        self.assertIs(calls[-1], bone)

        bone = RelationalBone(kind="dest_kind", update_level=by_all)
        self.assertIs(bone.get_update_level(skel, "relation"), RelationalUpdateLevel.Always)
        self.assertEqual(calls[-1], ("relation", bone, skel))

        bone = RelationalBone(kind="dest_kind", update_level=lambda: RelationalUpdateLevel.OnRebuildSearchIndex)
        self.assertIs(bone.get_update_level(skel, "relation"), RelationalUpdateLevel.OnRebuildSearchIndex)

    def test_invalid_level_is_rejected(self):
        from viur.core.bones import RelationalBone

        with self.assertRaises(TypeError):
            RelationalBone(kind="dest_kind", update_level="always")

    def test_deprecated_int_level_is_converted(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        with self.assertWarns(DeprecationWarning):
            bone = RelationalBone(kind="dest_kind", update_level=2)
        self.assertIs(bone.update_level, RelationalUpdateLevel.OnValueAssignment)

    def test_deprecated_parameter_name(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        with self.assertWarns(DeprecationWarning):
            bone = RelationalBone(kind="dest_kind", updateLevel=RelationalUpdateLevel.OnValueAssignment)
        self.assertIs(bone.update_level, RelationalUpdateLevel.OnValueAssignment)

    def test_deprecated_attribute(self):
        from viur.core.bones import RelationalBone
        from viur.core.bones.relational import RelationalUpdateLevel

        bone = RelationalBone(kind="dest_kind")
        with self.assertWarns(DeprecationWarning):
            self.assertIs(bone.updateLevel, RelationalUpdateLevel.Always)
        with self.assertWarns(DeprecationWarning):
            bone.updateLevel = RelationalUpdateLevel.OnValueAssignment
        self.assertIs(bone.update_level, RelationalUpdateLevel.OnValueAssignment)

    def test_relations_are_written_with_the_level_of_the_skeleton(self):
        """The level a callable decides is what ``update_relations`` filters on later."""
        from viur.core import db
        from viur.core.bones import RelationalBone
        from viur.core.bones import relational
        from viur.core.bones.relational import RelationalUpdateLevel

        bone = RelationalBone(kind="dest_kind", update_level=self._frozen_level)
        bone._ref_keys = {"key", "name"}
        key = db.Key("src_kind", 1)
        ref = mock.MagicMock()
        ref.__getitem__.side_effect = {"key": db.Key("dest_kind", 2)}.__getitem__
        ref.serialize.return_value = db.Entity(db.Key("dest_kind", 2))

        for is_frozen, expected in ((False, RelationalUpdateLevel.Always),
                                    (True, RelationalUpdateLevel.OnValueAssignment)):
            skel = mock.MagicMock()
            skel.__getitem__.side_effect = {"relation": {"dest": ref, "rel": None}, "is_frozen": is_frozen}.__getitem__
            skel.dbEntity = None

            query = mock.MagicMock()
            query.filter.return_value = query
            query.iter.return_value = []

            with mock.patch.object(relational.db, "Query", return_value=query), \
                    mock.patch.object(relational.db, "put") as put:
                bone.postSavedHandler(skel, "relation", key)

            (entities,), _ = put.call_args
            self.assertEqual([e["viur_relational_updateLevel"] for e in entities], [expected.value])

    def test_refresh_skips_a_skeleton_whose_level_is_on_value_assignment(self):
        from viur.core.bones import RelationalBone

        bone = RelationalBone(kind="dest_kind", update_level=self._frozen_level)

        for is_frozen, refreshed in ((False, True), (True, False)):
            skel = {"relation": {"dest": None, "rel": None}, "is_frozen": is_frozen}
            with mock.patch.object(bone, "iter_bone_value", return_value=[]) as iter_bone_value:
                bone.refresh(skel, "relation")
            self.assertEqual(iter_bone_value.called, refreshed)
