# Changelog

This file documents any relevant changes done to ViUR-core since version 3.

## [3.9.8]

- build: Ask for the version in scripts/release.sh
- feat(db): `db.put()` with `create` and `update` for insert and update (#1849)
- feat: `@force_post(params=...)` to accept parameters only in the body (#1855)
- fix: Answer a query string with invalid UTF-8 with 400 instead of 500 (#1851)
- fix: Count only failed attempts of the second factor (#1859)
- fix: Don't persist a lifetime-computed value of an entity that is not written yet (#1852)
- fix: Keep encoded characters in redirect URLs (#1846)
- fix: `LoginKey.login()` calls removed `render.loginSucceeded()` (#1847)
- fix: Percent-encode and limit the `x-viur-error` header (#1854)
- fix(router): Answer CORS preflight requests for `@force_post` methods (#1850)
- fix: Security fixes for the User module, sessions and history
- fix(skeleton): keep blocking errors in `BaseSkeleton.fromClient` (#1829)
- fix: `TimeBasedOTP.updateTimeDrift` calls the undefined `_get_otptoken()` (#1853)
- test(db): remove the `__key__ IN` guard obsolete with google-cloud-datastore 2.27.2 (#1848)

## [3.9.7]

- build: scripts/release.sh for minor release management
- fix(db): build `__key__ IN` as `Or` of equality filters (#1838)
- fix(db): keep `exclude_from_indexes` when reading entities from the memcache (#1839)
- fix: `File.set_image_meta` retries forever on images above Pillow's pixel limit (#1842)
- fix: Loosen `gunicorn` range to allow 27 (#1827)
- fix: Pass `counter_offset` as keyword to `TOTP.at()` for pyotp >= 2.11 (#1844)
- fix: Prevent endless recursion in `ConfigType.__repr__` (#1828)
- fix: Typo in `no_ssl_check_urls` path (#1843)

## [3.9.6]

- feat: translate `AddressRelSkel` bone descriptions via i18n (#1822)
- fix: Allow the App Login Flow for every authenticated user (#1825)
- fix: Match `redirect_whitelist` patterns per URL component (#1824)
- fix(user): pass the second factor template context always as `params` (#1821)

## [3.9.5]

- fix: Call `InitializeThreadingApis()` before the startup tasks (#1803)
- fix: Loosen `pillow`, `Deprecated` and `appengine-python-standard` ranges (#1810)
- fix(docs): Update dependencies to Sphinx 9 and use `css_tag` in the theme (#1812)

## [3.9.4]

- feat(bones): add `sort` to SelectBone, translate and sort SelectCountryBone names (#1795)
- feat(bones): add `state` to AddressBone (#1794)
- feat(file): Blob amending via `getUploadURL(amend=...)` (#1785)
- feat(NumericBone): add `round`-parameter for decimal mode
- fix: resolve skeleton paths relative to the core first (#1798)
- fix: split path parsing and routing in `Router` (#1804)
- fix: Treat `viur-relations` entries with empty `dest` as corrupt (#1799)
- fix(bones): escape literal dashes in ZIP code patterns so browsers accept them (#1797)
- fix(RelationalBone): Support shortkeys in queries and consistency (#1807)
- fix(site): raise NotFound for template names containing ".." or "/" (#1808)

## [3.9.3]

- fix(bones): keep client coordinates in AddressBone (#1790)
- fix(bones): scope the compute recursion guard to skeleton and thread (#1793)

## [3.9.2]

- feat: `conf.db.transaction_attempts` (#1787)
- fix: `tuple` in `in_filter` (#1786)

## [3.9.1]

- doc: Adding `whatsnew` guides for v3.8 + v3.9
- feat(bones): strict mode rejects unknown bone attributes (typo guard) (#1724)
- fix(bones): Improve `compute`-feature in several ways (#1781)
- fix(bones): make `FileBone.DEFAULT_REFKEYS` actually extendable (#1783)
- fix(db): invalidate cache entries outdated by a transaction (#1782)

## [3.9.0]

- chore: Deprecate endpoint `/vi/getStructure` (#1616)
- chore: Move `BaseSkeleton` into own `base.py`-module (#1738)
- doc: Docstrings for compute-related enum variants
- doc: Fix seo_language_map in docstring
- docs: Architecture Decision Records (ADRs) for viur-core (#1769)
- feat:  `SpatialBone`  extend `setBoneValue` to accept `dict` with lat/lng aliases (#1705)
- feat: `CodeBone`, `LogicsBone`, `JinjaBone` and `PythonBone` (#1668)
- feat: `NumericBone` with decimal-support (#1666)
- feat: Add `AddressBone` (#1712)
- feat: Add `after_from_client` (#1708)
- feat: Add `contrib` package with `RequestRateLimit` validator (#1690)
- feat: Add `escape_html`-parameter to `TextBone` (#1751)
- feat: Add `FlushCacheTask` for maintenance (#1748)
- feat: Add `keys_only`-tooling for `Query` (#1586)
- feat: Add `LoginKey` auth provider to `contrib` (#1691)
- feat: Add `vi/routes`-endpoint (#1689)
- feat: Add cache layer for the datastore adapter (#1514)
- feat: Add check for compute in getUniquePropertyIndexValues (#1316)
- feat: Add i18n fallback languages (#1735)
- feat: Add lifecycle hooks for `Request` (#1701)
- feat: Add Query.iter_skel() to iterate over SkeletonInstances (#1747)
- feat: Add QueryOrder and Tests (#1699)
- feat: Check `conf.valid_application_ids` with `fnmatch` and generally make it optional (#1590)
- feat: Combine setting and config for the admin (#1620)
- feat: Configurable named datastore database and namespace (#1743)
- feat: create security keys in batches via create(amount=...) (#1766)
- feat: Extend bones to `tags`-feature (#1745)
- feat: Implement `preprocess`-function to `Skeleton.patch` (#1625)
- feat: Implement `TypeVar` for `Skeleton` and make `SkeletonInstance` `Generic` (#1412)
- feat: Implement new version of `@ResponseCache` decorator (formerly `@enableCache`) (#1446)
- feat: make translation sources pluggable (#1736)
- feat: Provide `Email`-module (#1678)
- feat: Re-Add trace-queries logging (#1642)
- feat: Refactor and improve `getUniquePropertyIndexValues` (#1681)
- feat: Replace client-side `MultiQuery` with native Datastore operators (#1700)
- feat(security): implement Reporting-Endpoints header (#1757)
- feat(StringBone): make `escape_html` globally configurable via `conf` (#1706)
- fix: `BooleanBone` doesn't respect `vfunc/isInvalid` (#1694)
- fix: `cache.flushCache` code path improvement (#1682)
- fix: `cloudfunction_thumbnailer` filename verification (#1773)
- fix: `ColorBone` rejects misplaced `#` and non-string values (#1753)
- fix: `DateBone` `now` parsing (#1754)
- fix: `db.keyHelper` was not flagged as deprecated
- fix: `Email`-module requires to provide cloned edit skels (#1733)
- fix: `getDefaultValue` shares one list across all languages of a multiple bone (#1752)
- fix: `RelationalBone.postDeletedHandler` limit (#1767)
- fix: `Skeleton.write()` must not resurrect removed bones (#1777)
- fix: Add `setSystemInitialized` in `SeoKeyBone` to set the languages (#1703)
- fix: Avoid compute bones when the skel in deleted in a cascade (#1581)
- fix: Code fixes due long aging and invalid merge
- fix: guard Skeleton_Cls import in instance.py to break circular import (#1710)
- fix: Import `pprint` as `pp` (#1579)
- fix: import cycle on direct `viur.core.skeleton` import, and test isolation (#1759)
- fix: known bugs quick fixes (#1770)
- fix: Make user `Status` an `IntEnum` for cross-project comparability (#1737)
- fix: Reject RFC 5321 violations in EmailBone local part (#1696)
- fix: resolve further known bugs (#1772)
- fix: Use `history` as default kindname (#1775)
- fix: validate required `FileBone` refKeys and export `max_file_size` (#1755)
- fix(db): repair the datastore cache read path (#1760)
- fix(email): remove hard retry cap to allow recovery from transient failures (#1749)
- fix(file): parse absolute download URLs and an appended file name (#1750)
- fix(tree): delete a node only after its entire subtree is gone (#1731)
- fix(utils): `Decimal` support in `viur.core.utils.json` (#1774)
- perf: `RelationalBone.postSavedHandler` batched writes (#1768)
- refactor: Deprecate `/vi/getVersion` and `/vi/settings` (#1669)
- refactor: migrate CaptchaBone to reCAPTCHA Enterprise (#1680)
- refactor: Provide and use `_can_access`-function in vi-render (#1659)
- refactor: Use `db.KeyType` type annotation in several places (#1639)
- refactor(bones): restructure `EmailBone.isInvalid` validation (#1730)
- test: Add unit tests for Bones and App Login Flow (get_cookie_for_app, apply_login_cookie) (#1661)

## [3.8.45]

- fix: Pass `counter_offset` as keyword to `TOTP.at()` for pyotp >= 2.11 (#1844)
- fix: Loosen `gunicorn` range to allow 27 (#1827)

## [3.8.44]

- fix: Match `redirect_whitelist` patterns per URL component (#1826)
- fix: Store string values of `KeyBone` as `db.Key` (#1823)
- fix: Try the next union member when a member raises `NotAcceptable` (#1819)

## [3.8.43]

- fix: Count the `iter_bone_value` index per language for multi-language multiple bones (#1814)
- fix: Limit the default `up_to` of `Query.count` to i32 (#1817)
- fix: Loosen `pillow`, `Deprecated` and `appengine-python-standard` ranges (#1811)
- fix(`RecordBone`): Drop only the `viur-relations` of removed record values (#1813)
- fix(`RecordBone`): Forward `performMagic` to the sub-bones (#1815)

## [3.8.42]

- fix(RelationalBone): Support shortkeys in queries and consistency (#1807)
- fix: Treat `viur-relations` entries with empty `dest` as corrupt (#1799)

## [3.8.41]

- fix(bones): scope the compute recursion guard to skeleton and thread (#1793)

## [3.8.40]

- feat: Set `FileSkel.serving_url` via `compute`-function (#1789)
- fix: Backport `compute`-feature improvements and `None`-value handling (#1788)

## [3.8.39]

- fix: SEO key collision resolution was reverted on every write (#1778)

## [3.8.38]

- fix: `allow_client_defined` was not in `List.view` (#1771)

## [3.8.37]

- fix(tasks): honour `_call_deferred=False` when no queue is reachable (#1758)
- chore: update outdated ISO country codes for `SelectCountryBone` (#1765)

## [3.8.36]

- fix: `read_all_modules` overwrites existing `ModuleConf` entries (#1762)

## [3.8.35]

- fix: refresh each source entity only once in `update_relations` (#1756)
- fix: `db.keyHelper` was not flagged as deprecated

## [3.8.34]

- fix(bones): `getDefaultValue` shares one list across all languages of a multiple bone (#1752)
- fix(file): parse absolute download URLs and an appended file name (#1750)
- fix(email): remove hard retry cap to allow recovery from transient failures (#1749)

## [3.8.33]

- fix: `RelationalBone.relskels_from_keys` mispairs relations on missing keys (#1746)
- cicd: Add Python 3.14 to Test GitHub Action (#1744)
- fix(file): guard against already-removed blob-lock in GC (#1741)

## [3.8.32]

- fix(file): honor the configured download-URL expiration in `add` (#1740)
- fix(file): correct expiry check in `parse_download_url` (#1739)
- fix(bones): reject invalid domain labels in `EmailBone` (#1722)
- fix: i18n `_last_reload`-debounce (#1734)

## [3.8.31]

- fix: New user status without enum (#1726)
- fix: Tree: Handle broken `parententry`-chains on `move` (#1728)

## [3.8.30]

- fix(i18n): Tolerate relative filenames in `add_missing_translation` (#1721)
- fix(request): allow same-site requests in FetchMetaDataValidator (#1720)

## [3.8.29]

- fix: Normalize parsed `db.Key` to current `project_id` (#1719)
- fix: `SkelModule.add_or_edit` should use `amend=True` on edit (#1718)

## [3.8.28]

- fix: Loosen overly strict dependency ranges (#1716)
- fix: Several `History` improvements (#1715)

## [3.8.27]

- feat(security): allow all CSP level 3 directives in `addCspRule` (#1714)
- fix: Improve reporting of locked values for devs (#1713)
- fix: Add check for path change in script onEdited (#1702)

## [3.8.26]

- fix: propagate user-entity changes into active sessions on edit (#1704)
- fix: `RelationalBone.getSearchTags` should ignore any falsy values (#1707)
- fix: `SignatureDoesNotMatch` for filenames containing `+` (#1697)
- fix: Import Testbed on dev-server only (#1695)

## [3.8.25]

- fix: `utils.get_base_url()` using urllib.parse (#1686)

## [3.8.24]

- fix: unescape short-form HTML numeric entities in download filename (#1679)
- fix: `RelationalBone._atomic_dump()` raises `KeyError` (#1684)

## [3.8.23]

- cicd: upgrade Read the Docs build image to `ubuntu-24.04` (#1675)
- fix: `hmac_verify` must return `False` instead of raising TypeError (#1673)
- fix: expand refKeys wildcard patterns to actual bone names (#1670)
- fix: Reject invalid `dest_key` types early in `RelationalBone.singleValueFromClient` (#1674)

## [3.8.22]

- feat: `utils.get_base_url()` refactors `getHostUrl()` (#1665)
- feat: SkeletonMaintenanceTask with code highlighting (#1667)
- fix: postSavedHandler should ignore `value == None` (#1664)
- fix: Add Argument for `conf.user.redirect_whitelist` (#1663)

## [3.8.21]

- fix: `BaseBone._get_distinct_hash` (#1662)
- fix: Whitelist redirect_to in `get_cookie_for_app` to prevent open-redirect attacks (#1660)
- feat: Implement endpoints for App Login Flow via session cookie (#1657)
- chore: update copyright year to 2026 (#1656)

## [3.8.20]

- fix: `postSavedHandler` should ignore `value["rel"] == None` (#1645)
- fix: `PurePath.relative_to()` does no longer support multiple arguments (#1646)
- fix: Convert digit-only `id_or_name` attributes to `int` (#1649)
- fix(cicd): Add RSA package (#1650)
- refactor: `db.fix_unindexable_properties` (#1647)

## [3.8.19]

- fix: Adding further cases for deprecation handling (#1644)
- fix: Unescape file name for `serving_url` generation (#1643)
- fix: `renderSkelValues` and `renderBoneValue` for backward compatibility (#1641)

## [3.8.18]

- refactor: Provide `db.KeyType` for better integration

## [3.8.17]

- fix: `utils` replace map (#1632)
- fix: Call `Tree.canAdd` with `SkeletonInstance` in `Tree.clone` (#1631)
- fix: Call postSavedHandler on UsingSkel (RelSkel) (#1637)
- fix: switch from coverage-badge to genbadge (formerly #1629)
- fix: viur-migrate (#1634)
- refactor: Use `KeyType` for `isinstance` checks (#1638)

## [3.8.16]

- fix: Propagate `@property` from Skeleton to `SkeletonInstance` that belongs to a `RefSkel` + reset `renderPreparation` (#1623)
- fix: `UserPassword.pwrecover` should strip the recovery_key (#1621)
- fix: Use new vi-admin code-feature with syntax highlighting (#1615)

## [3.8.15]

- fix: `ComputeMethod.Always` fails when skeleton is being rendered (#1614)

## [3.8.14]

- fix: No exception raise on compute attempt on deleted RefSkel (#1608)

## [3.8.13]

- fix: `RelationalBone.refresh()` should write a clean dbEntity (#1609)
- fix: Raise error 400 on broken UTF-8 URL request (#1610)

## [3.8.12]

- fix: `skel.read()` with `create`-mode totally broken (#1607)
- fix: `KeyBone.serialize()` didn't evaluate compute-OnWrite (#1606)

## [3.8.11]

- feat: Provide a `shortkey` bone with each Skeleton (#1598)
- fix: `BaseBone.dump()` uses unused variable `ret` (#1603)
- fix: `ComputeMethod.Always/Lifetime` on unwritten Skeleton (#1605)
- fix: `FileBone.postSavedHandler()` cannot be used outside of request (#1597)
- fix: `RecordBone.postDeletedHandler()`: Check if the index is None (#1604)

## [3.8.10]

- fix: RawBone looses its value when invalid (#1595)

## [3.8.9]

- fix: `Tree._clone_recursive` internal call (#1593)
- fix: `RecordBone(multiple=False)` raise exception (#1591)

## [3.8.8]

- doc: Fix seo_language_map in docstring
- feat: `skel.patch()` with internal-mode default (#1587)
- feat: Check `conf.valid_application_ids` with `fnmatch` and generally make it optional (#1590)
- revert: Change regarding `self.onLogin()` in ViUR3 (#1584)

## [3.8.7]

- fix: Avoid compute bones when the skel in deleted in a cascade (#1581)
- fix: Import `pprint` as `pp` (#1579)
- doc: Docstrings for compute-related enum variants
- fix: `json.default.renderSkelValues` with correct stacklevel

## [3.8.6]

- fix: Update `pillow>=11` (#1576)
- fix+refactor: `File.thumbnailer` with better debug and `try...except` around resize (#1576)

## [3.8.5]

- fix: `FileBone` with bullet-proven default `refKeys` (#1575)

## [3.8.4]

- fix: `select_authentication_provider` must be reachable (#1574)
- fix: `User.onLogin()` shall be called earlier (#1573)
- fix: catch errors for annotated int or float arguments and reraise chained NotAcceptable (#1572)
- fix: Invalid use of `skel.patch()` in `update_relations` (#1571)
- fix: add bone name in assert error for better debugging in RelationalBone (#1568)
- fix: `Skel.fromClient(amend=True)` doesn't respect required unsets (#1567)

## [3.8.3]

- fix: Improve ActionSkels in `UserPassword.pwrecover` for ViForms (#1563)

## [3.8.2]

- fix: ActionSkel paradigm for `user.UserPassword.pwrecover` (#1561)
- fix: Handle unconfigured template in HTML-render (#1559)
- fix: `Script.get_importable()` must fail when there are no files (#1560)

## [3.8.1]

- fix: Add fallback if no importables are found (#1557)
- fix: `RelationalBone.getReferencedBlobs` fails with new `update_relations` (#1556)

## [3.8.0]

- chore: Disable all compatibility flags by default (#1413)
- chore: Enforce config strict mode (#1411)
- chore: Lift viur-core to Python >= 3.12 (#1516)
- chore: Remove Pipfile and Pipfile.lock
- docs: `Skeleton.patch()` docstring was outdated
- docs(cicd): Fix .readthedocs.yaml
- docs(cicd): Update to Python 3.13 and latest sphinx (#1530)
- feat: `conf.db.query_default_limit` and `conf.db.query_external_limit` (#1492)
- feat: `db` re-integration of Google Datastore API (#1431)
- feat: `ImageBone` (and some little splitting of skeleton.py) (#1454)
- feat: `RelSkel.read()` with (dynamic) subskel shortcuts (#1510)
- feat: `Script.get_importable()` endpoint (#1451)
- feat: `SkeletonMaintenanceTask` (#1502)
- feat: Add `DeleteEntitiesIter` for `viur-transactionmarker` (#1440)
- feat: Add `readonly` to `SkeletonInstance` (#1104)
- feat: Add retries for `db.run_in_transaction` (#1465)
- feat: Allow `timedelta` for `session_life_time` (#1448)
- feat: Change user selections regarding login/secondfactor-providers to `ActionSkel`-paradigm (#1497)
- feat: extend `File.write()` to accept a `rootnode` and `folder` (#1308)
- feat: History module (#1441)
- feat: Make `skeleton.KeyType` generally available (#1527)
- feat: Move `db.conf` to `viur.core.config` (#1464)
- feat+refactor: `skel.dump()` for simplified value serialization (replacement for JSON value rendering) (#1000)
- fix: 'dlkey' is not availabale in possible 'rel'
- fix: `access_log` for `db.delete` (#1463)
- fix: `ensureDerived.update_relations()`-call
- fix: `ensureDerived` imports (#1499)
- fix: `getSearchTags` convert values to string (#1545)
- fix: `History` clean-up, part 1 (#1487)
- fix: `History`-module improvements (#1531)
- fix: `otp_timedrift` and its updating is broken and outdated (#1526)
- fix: `query.srcSkel is None`-test and removal of time
- fix: `ReadFromClientError`-usages with translated error messages (#1546)
- fix: `RelSkel.simplified()` invalid, must be `RelSkel.dump()`
- fix: `SelectBone.dump()` cannot handle Enum values (#1523)
- fix: `User.is_admin()` to determine User admin privileges (#1538)
- fix: `utils.ensure_iterable()` should handle `str` (#1496)
- fix: Add missing imports for skeleton (#1500)
- fix: Cookie lifetime (#1547)
- fix: db: Add a `Key` in `access_log` (#1466)
- fix: db: Set the correct variable in `order` (#1467)
- fix: Deprecation warning for replaced `renderSkelValues()`
- fix: Handle empty/unset `__update_relations_bones` (#1509)
- fix: History diff fixes
- fix: Hotfix `BaseBone.dump()`
- fix: Hotfix for BaseSkel.readonly()
- fix: Improved computed `skel["name"]` default
- fix: Provide `conf.i18n.auto_translate_bones` (#1542)
- fix: relational bone post saved handler (#1549)
- fix: Remove `bigquery` from the default databases (#1486)
- fix: Remove key form values_keys (#1548)
- fix: SEARCH_TAGS regex was too restricting (#1553)
- fix: set transaction marker in `request_data` (#1481)
- fix: Update skeleton write update relations (#1508)
- fix: Use `conf.main_app.file.create_download_url` due deprecation
- fix: Use `skel.dump()` in `History` (#1522)
- fix: Use of `skeleton.ReadFromClientErrorSeverity` invalid
- fix+refactor: `_tasks/list` and `SkelList` (#1525)
- fix+refactor: `(Raw|String|Text)Bone\.getSearchTags` (#1536)
- fix+refactor: `Tree.move()` (#1541)
- fix+refactor: `viur-relations` management, stack `RelationalBones` in `RecordBones` (#1515)
- refactor: `db.cache` (#1512)
- refactor: `ensureDerived` is now a JsonBone (#1517)
- refactor: `json.renderEntry` deprecations and improvements (#1521)
- refactor: `RelationalBone.fromClient()` (#1417)
- refactor: `skeleton.updateRelations`-task (#1495)
- refactor: Add `Database` `ConfigType` (#1520)
- refactor: Deprecate setDefaultLanguage (#1459)
- refactor: File-module reference should use instance (#1293)
- refactor: Improved `FetchMetaDataValidator` (#1484)
- refactor: Remove `print` in `key_helper` (#1501)
- refactor: Rename `IsInTransaction` to `is_in_transaction` (#1494)
- refactor: Replace old `db` calls (#1505)
- refactor: Replace old db calls (#1498)
- refactor: Silence Tasks logging (#1532)
- refactor: User-Login rendering (#1554)
- refactor+fix: `bounce`-flag and `amend`-handling (#1544)
- refactor+fix: `DateBone` and creationdate/changedate computes (#1551)

## [3.7.22]

- fix: Loosen `pillow` range and drop the `urllib3` pin (#1818)

## [3.7.21]

- fix: Remove renderPreparation of nested skeletons (#1511)
- fix: Add `try/except` for `get_language_from_header` (#1507)

## [3.7.20]

- fix: Ensure redirect's location header is always utf-8 encoded/quoted (#1504)
- fix: Implement UTF-8 encoding for Content-Disposition header (#1503)
- fix: `translate.dump` does not yield anything if there's no pattern filter given (#1460)

## [3.7.19]

- feat: Pass `create` param in `Singleton.getContents()` to `Skeleton.read()` (#1493)
- fix: Make `TreeSkel.is_root_node` generally available (#1488)
- fix: Add check to allow override the core modules (#1477)

## [3.7.18]

- fix: Improve auth_userpassword login failure detection (#1480)
- fix: Avoid sending doubled Set-Cookie header (#1482)

## [3.7.17]

- cicd: Deploy to PyPI only
- cicd: Setup new `publish.yaml`
- chore: Update dependency gunicorn to >=23 (#1475)
- chore: Add translations for user status (#1474)

## [3.7.16]

- fix: `prototypes.List` shall default to `addSkel` on cloning (#1471)
- fix: `render.html.env.getSkel()` to handle nested modules (#1472)
- fix: Don't include bones in `change_list` which aren't in the current subskel (#1470)

## [3.7.15]

- fix: `processRemovedRelations` fails if the source entity has other relations set (#1468)

## [3.7.14]

- feat: Apply `escape_html`-flag in `StringBone.refresh()` (#1457)
- fix: `RelationalBone.setBoneValue([(multiple, using)])` case (#1462)
- fix: `TranslationSkel.name` may not contain upper-case characters (#1456)
- fix: Update user's data in session on `user/edit` (#1458)

## [3.7.13]

- chore: Remove logging  for cors (#1450)
- fix: `RecordBone` and prefix substitution (#1453)
- fix: Change call to `db.KeyHelper(adjust_kind)` to boolean (#1455)

## [3.7.12]

- fix: Further `Translation.dump()` clean-up (#1452)
- fix: `add_or_edit` edits entries with empty skeleton (#1449)

## [3.7.11]

- fix: Fixes for `/_translation/dump`
- fix: Better handling of invalid blob keys in `File.download()` (#1444)

## [3.7.10]

- fix: General fixing and clean-up on `translate()` (#1364)
- fix: don't compute a bone in a not existing relation (#1443)
- fix: `NumericBone.singleValueUnserialize` is now working more stable (#1442)

## [3.7.9]

- chore: Remove legacy `viur-queued-tasks` code (#1433)
- feat: Evaluate `x-viur-bonelist` on default `viewSkel()` (light-version) (#1415)
- feat: Implement `conf.tasks_default_queues` (#1434)
- feat: Implement `on_delete` hook/event for sessions (#1438)
- fix: `File.onEdit()` executes "leaf"-related stuff regardless of the `skelType` (#1439)
- fix: `NumericBone.singleValueUnserialize` can't handle `str` (#1437)
- fix: Check in `updateRelations` if `request_data` exist (#1435)
- fix: Make `skeleton.listKnownSkeletons` always sorted (#1430)
- fix: Type annotation `None` now correctly supported with value-check and `"null"` (#1429)
- perf: Add check to avoid redundant `ensureDerived` calls (#1428)

## [3.7.8]

- fix: `NumericBone` ignores precision on read & write (#1425)
- fix: Hotfix for `Skeleton.write()` with wrong dbEntity (#1424)

## [3.7.7]

- fix: `Skeleton.write()` returns full skeleton (#1421)
- fix: Hotfix for #1391: missing skeltype-check (#1420)
- fix: Hotfix for decorator `@skey` introduced by #1394 (#1419)
- fix: Keep `None` in `BooleanBones` (#1418)
- fix: Replace deprecated `ensureOwnModuleRootNode` with `rootnodeSkel` (#1414)

## [3.7.6]

- fix: `Tree.add_or_edit()` should require for parententry (#1410)
- fix: Custom decorators do not work with `Method`-wrapper (#1394)

## [3.7.5]

- feat: Implement `CloneBehavior` + `CloneStrategy` for a bone-individual clone behavior (#1401)
- fix: `conf.i18n.add_missing_translations` the right way (#1409)
- fix: f-string not Python < 3.12 compatible
- fix: Load user in a deferred task (#1406)
- fix: Make translations usable (#1408)

## [3.7.4]

- feat: Add missing `onAdd` and `onAdded` calls in `File` module and implement `set_image_meta` (#1391)
- fix: `BooleanBone.refresh()` doesn't respect language (#1407)
- fix: `FileBone.refresh()` should fix `serving_url` (#1404)

## [3.7.3]

- fix: Check for preflight requests in closed_systems (#1382)
- fix: Email methods has been renamed (#1395)
- fix: Improve and standardize `Script` module `vfuncs` (#1388)
- fix: Improve error reporting for unknown `RelationalBone` kinds (#1393)
- fix: Remove overwriting `action` from `@deprecated` decorator (#1389)
- fix: Use variable instead of custom name joining for public bucket (#1397)
- refactor: `RelationalBone.refresh()` (#1392)

## [3.7.2]

- doc: Fix `SyntaxWarning: invalid escape sequence '\*'` (#1372)
- feat: Provide `add_or_edit` root-only endpoint for importers (#1380)
- feat: Provide default `index`-function for `Tree` and `Singleton` (#1365)
- fix: `errors` not marked as a reserved word (#1374)
- fix: `FileLeafSkel._inject_serving_url()` is the better choice (#1362)
- fix: `SkelModule` not able to handle empty index definitions (#1373)
- fix: Provide bone name with assertion message (#1375)
- fix: Render bones which are `readOnly=True` not as `required=True` (#1371)

## [3.7.1]

- fix: `BooleanBone.setBoneValue` doesn't respect language (#1358)
- fix: `RelationalBone`: dict size change during iteration (#1359)
- fix: Regression from `canView()` refactoring (#1357)

## [3.7.0]

- chore: Adding file deprecations (#1268)
- chore: Drop python 3.10 support (#1175)
- chore: Merging of `migrate_config.py` and `viur-2to3.py` into `viur-migrate` tool (#1283)
- doc: Updated `BooleanBone` docstring (forgotten in #988)
- doc+fix: Added module docstrings, removed render defaults (#1253)
- feat Add session `setdefault` (#1140)
- feat: `conf.bone_html_default_allow` (#1278)
- feat: `FileBone(public=True)` for public files (#1241)
- feat: `render.render()` generalized action skel rendering (#1270)
- feat: `Skeleton.patch()` for transactional read/write (#1267)
- feat: `SkelModule.structure()` with actions and with access control (#1321)
- feat: `UriBone` (#1254)
- feat: Add `File.get_download_url()` (#1305)
- feat: Add `PeriodicTask` can handle `timedelta` as interval (#1133)
- feat: Add `PhoneBone` (#1205)
- feat: Add `read` method for `RefSkel` (#1193)
- feat: Add `scriptor` access flag (#1032)
- feat: Add `serialize_compute` and `unserialize_compute` to `BaseBone` (#1145)
- feat: add `skel.update` and `skel.__ior__` (#1103)
- feat: Add `sorted` feature to `MultipleConstraints` (#1186)
- feat: Add `SpamBone` (#1209)
- feat: Add `UidBone` (#1131)
- feat: Add charset `v_func` for `StringBone`  (#1183)
- feat: Add checksums for files (#1180)
- feat: Add CORS settings and set CORS header for OPTION CORS(-preflight) requests (#1215)
- feat: Add support for callable `defaultValue` in `BooleanBone` (#1274)
- feat: Add support for single value  and `__default__` for multi-lang bones (#1108)
- feat: Implement `EmailTransportSendgrid` (#1249)
- feat: Implement `EmailTransportSmtp` (#1251)
- feat: Implement abstract renderer (#1190)
- feat: Introduce `conf.email.sender_default` (#1294)
- feat: Load Session only when needed (#1277)
- feat: Make custom jinja filter `|fileSize` deprecated (#1272)
- feat: Make SkeletonInstance json serializable (#1262)
- feat: Provide `ignore`-parameter for `Skeleton.fromClient` (#1330)
- feat: Provide `User.is_active()` function (#1309)
- feat: Public-files repos and improved rootnodes
- feat: Retrieve default `descr` from bone's name in its Skeleton (#1227)
- feat+refactor: Improved and extended `Skeleton.subskel()` (#1259)
- fix: `File.write()` didn't return `db.Key` (#1303)
- fix: `KeyBone.singleValueUnseralize()` doesn't handle None (#1300)
- fix: `RelationalBone.singleValueFromClient` str-cast (#1269)
- fix: `SelectBone.singleValueFromClient()` can't handle `Enum` values (#1320)
- fix: `Session.__delitem__` causes endless recursion (#1208)
- fix: `Skeleton.subskel()` and `SkeletonInstance.clone()` (#1297)
- fix: `SkeletonInstance` must accept `bone_map` and deprecated `clonedBoneMap` (#1286)
- fix: `SpamBone` consumes default iterator once (#1326)
- fix: `SpamBone` regression of descr-property (#1246)
- fix: `SpamBone`'s descr not available without session (#1324)
- fix: `uploadKey` wrong in `getUploadUrl` (#1301)
- fix: `User.is_active()` without status-bone (#1331)
- fix: Add `__set_name__` in `__setattr__` for bones (#1312)
- fix: add `serving_url`  to `FileBone`s default `refKeys` setting (#1344)
- fix: Add datetime import in email.py (#1225)
- fix: Add default param for `createRelSkelFromKey` (#1304)
- fix: Allow `list` in `SpatialBone` `setBoneValue` (#1335)
- fix: Calling `db.KeyHelper` with `None` raises a unhandled `NotImplementedError` (#1281)
- fix: Clean-up `KeyBone` and added unserialization (#1204)
- fix: Cleanly collect renders from Python module (#1230)
- fix: Comment out annoying `"final append..."` logs (#1319)
- fix: Extend `viur_migrate` to further conf keys (#1298)
- fix: Handle `RefSkel`s in `unserialize_compute` differently (#1295)
- fix: handle gracefully downloadurls and srcsets with optional languages overwrite for files (#1266)
- fix: Hotfix bugfix for `SelectBone.singleValueFromClient`
- fix: Improve interval format warning in `PeriodicTask` (#1199)
- fix: Improve ValueError message on invalid `email.transport_class` (#1318)
- fix: Improved signature test on callable `defaultValue` (#1284)
- fix: Lower deprecations for `Skeleton.fromDB/toDB` (#1345)
- fix: multiple bones with languages have the wrong default value (#1282)
- fix: Name `f"server.modules.user.accessright.{right}"` correctly (#1317)
- fix: provide `key_rel_list` as list of tuples and not only a list (#1291)
- fix: refactor _tagsFromString to _tags_from_str (#1279)
- fix: Remove check if logged-in in `UserPassword.login()` (#1310)
- fix: Remove urlencode (#1271)
- fix: Rename create_serving_url into inject_serving_url (#1241)
- fix: Return a `list` instead of `None` in `RelationalBone.relskels_from_keys` (#1334)
- fix: Test `user["status"]` at one place (#1292)
- fix+doc: PeriodicTask (#1247)
- refactor: `BaseBone.buildDBSort` (#1077)
- refactor: `DatabaseAdapter` with simplified triggers (#1198)
- refactor: `relationalBone.serialize()` (#1087)
- refactor: `RelationalBone.setBoneValue()` (#1081)
- refactor: `Skeleton`-API rework (#1264)
- refactor: Improve `db.IsInTransaction`-mode in `Skeleton.patch()` (#1289)
- refactor: Move datastore index retrieval to `SkelModule` (#1231)
- refactor: Move special system arguments for `CallDeferred` in `make_deferred`'s signature (#1143)
- refactor: Remove `xml` renderer (#1192)
- refactor: Replace `db.encodeKey` by `str`-cast (#1302)
- refactor: Send emails from `EmailTransport` instances instead of class (#1250)
- refactor: Sub-class `Session` from `db.Entity` to behave `dict`-compliant (#1153)

## [3.6.32]

- feat: Backport request preflight checks for 3.6 (#1383)

## [3.6.31]

- fix: a `not caseSensitive` bone should lock the lower value (#1378)
- fix: skip `cached_property` in `Module._update_methods` (#1377)
- fix: determine a better path for a new `TranslateSkel` (#1367)
- fix: Ensure derives are generated in `FileBone` inside a `RecordBone` too (#1370)

## [3.6.30]

- fix: `SelectBone.singleValueFromClient` doesn't accept `Enum` (#1320, #1351)

## [3.6.29]

- fix: Don't create a CSP nonce if unsafe-inline is enabled (#1347)

## [3.6.28]

- fix: Hotfix for refactored `getSkel()` ported down from 3.7 source (#1341)

## [3.6.27] - (broken)

- feat: add more filter-options to `SelectCountryBone` (#1346)
- fix+refactor: html-render `getSkel()` and `getList()` (#1341)
- fix: `SkelModule.default_order` generalized (#1340)

## [3.6.26]

- feat: `pattern`-parameter for `Translation.get_public()` (#1337)
- fix: Correct `translation_key_prefix_skeleton_bonename` and `translation_key_prefix_bonename` (#1336)

## [3.6.25]

- fix: Revert changes from #1323 (#1332)
- fix: Store written db_obj in `toDB` on source skel (#1333)
- fix: `JsonBone` validate `object` and `list` too (#1329)

## [3.6.24]

- feat: `SkelModule.structure()` with actions and with access control (#1321)
- feat: Public translations interface (#1323)
- fix: `File.parse_download_url()` handles dlpath wrong (#1328)

## [3.6.23]

- feat: Support enum type in exposed methods (#1313)
- fix: Add `**kwargs` to skeleton meta classes (#1314)

## [3.6.22]

- fix: `default_order`-code raises `errors.Unauthorized()` on MultiQuery (#1299)
- fix: `UserSkel.__new__()` cannot be subSkel'ed (#1296)

## [3.6.21]

- fix: `Skeleton.processRemovedRelations` unable to handle empty values (#1288)

## [3.6.20]

- fix: `File.parse_download_url()`: `too many values to unpack` (#1287)

## [3.6.19]

- fix: Rename `type_postfix` on `BaseBone` into `type_suffix` (#1275)

## [3.6.18]

- fix: Cast category to str() for ascii check (#1263)

## [3.6.17]

- feat: `type_postfix` on `BaseBone` and `select.access` in `UserSkel` (#1261)

## [3.6.16]

- fix: @access-decorator (#1257)
- fix: Delete bones set to `None` from a Skeleton (#1258)

## [3.6.15]

- fix: `Skeleton.toDB()`s `is_add` determined wrong (#1248)
- feat: Improve `CaptchaBone` (#1243)

## [3.6.14]

- feat: Extend `CONTRIBUTING.md` with Coding Conventions (#1233)
- fix: `File`-module allows to upload into non-existing node (#1235)
- fix: `MultipleConstraints` as intended (#1228)
- fix: Improve `NumericBone.singleValueFromClient` (#1245)
- fix: Inconsistency raises AssertionError (#1237)
- fix: null-key always written into `viur-relations` (#1238)
- refactor: `__build_app` function clean-up and make all modules accessible (#1240)
- refactor: Improved `RelationalConsistency.PreventDeletion` validation (#1244)
- refactor: Move datastore index retrieval to `SkelModule` (#1239)

## [3.6.13]

- doc: Fix RelationalBone docstring (#1226)
- chore: Use `pyproject.toml` as new SSOT packaging system (#1224)
- feat-fix: Wrap `descr` and `params.category` in `translate` object for auto translating (#1223)

## [3.6.12]

- feat: Add `EmailTransportAppengine` as default email transport class (#1210)
- feat: Improve email attachments (#1216)
- feat: Render `SelectBone` values in dict-style (#1203)
- fix: `RecordBone.getReferencedBlobs` should collect references for all bones (#1213)
- fix: `viur-core-migrate-config` should replace sendinblue and mailjet configs as well (#1200)
- refactor: `email`-module/`EmailTransportMailjet` fixes (#1212)

## [3.6.11]

- fix: Changed `EmailTransportMailjet` mimetype detection to `puremagic` (#1196)

## [3.6.10]

- fix: Remove `default_order` fallback from `List` (#1195)
- feat: store compute value on unserialize (#1107)
- fix: Add `google.cloud.logging_v2.handlers.transports.background_thread` to the `EXCLUDED_LOGGER_DEFAULTS` (#1177)

## [3.6.9]

- fix: `default_order` and `query.queries` can be a list (#1188)
- fix: Keep HTML-entities in `HtmlSerializer` (#1184)

## [3.6.8]

- fix: Allow dict-filters for `default_order` (#1169)
- fix: Pre-process object for JSON encoding (#1174)

## [3.6.7]

- fix: `ViURJsonEncoder` doesn't handle `db.Entity` (#1171)
- fix: codecov
- cicd: Enable tests for python 3.12 (#1167)
- fix: More invalid replacements in `migrate_config.py` (#1166)
- feat: Add `EmailTransportMailjet` to `email.py` (#1162)
- Change of LICENSE from LGPL into MIT (#1164)

## [3.6.6]

- fix: Don't obfuscate any route with character replacements (#1161)
- feat: View script by path (#1156)
- fix: Make `Translation`-module `admin_info` configurable (#1158)
- fix: Support `/deploy/admin` folder as well (#1159)

## [3.6.5]

- feat: Implement `fromClient(amend=True)` feature (#1150)
- chore: Update dependencies (fix for CVE-2024-28219) (#1151)
- fix: Fix deprecated `parse_bool` call (#1149)
- fix: `list` should handle unsatisfiable queries (#1148)

## [3.6.4]

- fix: Enfore serialized values are always strings in the datastore (#1146)
- fix: RelationalBone `serialize` add super call (#1119)
- fix: Add missing import of `PIL.ImageCms` (#1144)
- fix: Re-add `StringBone`s `max_length` check (#1142)
- fix: Replace deprecated `utils.getCurrentUser` (#1139)

## [3.6.3]

- fix: Avoid `*AbstractSkel`s from being initialized (#1136)
- fix: Replace old dict `conf` access with attribute access (#1137)

## [3.6.2]

- fix: Remove comma in f-string (#1135)
- fix: target_version was always `None` (used the default version) (#1134)
- fix: Improve `List.default_order` to respect languages config (#1132)

## [3.6.1]

- fix: Add `_call_deferred`-parameter for super-calls (#1128)
- feat: Implement `translation_key_prefix` for `SelectBone` values (#1126)
- fix: Pass arguments in `JsonBone.__init__()` to `super()` call (#1129)
- fix: Improving several `User` auth method handling (#1125)
- fix: `TimeBasedOTP.start()` should use UserSkel (#1124)
- fix: Broken access to methods in `File` class by refactoring (#1122)

## [3.6.0]

- fix: Add `is None`-check for bone values with languages (#1120)
- feat: Provide `LoginSkel` on `UserPassword.login` (#1118)
- feat: `default_order` should support multiple orders as well (#1109)
- fix: Add `_prevent_compute` for computed bones (#1111)
- feat: Set icon in admin_info of translation module (#1113)
- fix: Handle non-ASCII characters in username comparison (#1112)
- fix: file module typo `UnprocessableEntity` (#1105)
- feat: Allow `None` as defaultValue in BooleanBone (#988)
- feat: Support `*`-wildcard postfix in `refKeys` for `RelationalBones` (#1022)
- feat: Implement `utils.parse.timedelta` (#1086)
- refactor: `File.getUploadURL()` (#1050)
- fix: Improving `utils` deprecation handling (#1089)
- refactor: Remove old code (#1094)
- feat: Add deprecation handling to `skeleton` (#984)
- fix: `vi.canAccess` based on fnmatch config setting (#1088)
- fix: `compute` and `unserialize_raw_value` for `JsonBone` (#1093)
- chore: Update requirements to latest patchlevels (#1091)
- feat: Add closed system (#1085)
- feat: `UserPrimaryAuthentication.next_or_finish` handler (#997)
- refactor: Replace securitykey duration with `timedelta` (#1083)
- feat: `utils.json` module / improving `JsonBone` (#1072)
- refactor: Remove `extjson`, fallback to `json` (#1084)
- feat: Require abstract `METHOD_NAME` for any `UserAuthentication` (#1059)
- feat: Allow `None` in `skel setBoneValue` (#1053)
- feat: Provide `default_order` for `List` and `Tree` (#1076)
- feat: securitykey  create duration allow timedelta (#1078)
- fix: Remove `self` from `create_src_set` (#1079)
- fix: `read_all_modules` after  #1073 and #1037 and merge 2a2b76ec16 (#1074)
- fix: Make ViUR runable again after the extremely security-relevant PR #1037 (#1075)
- fix: Remove default `P.html = True` from prototypes (#1037)
- fix: new icon naming scheme in modules (#1069)
- refactor: `tasks` module (#1016)
- fix: Use `__getattribute__` instead of `__getattr__` for super call in utils (#1065)
- fix: correctly set `refKeys` to get merged in (#1066)
- refactor: `RelationalBone`s `refKeys` and `parentKeys` as set (#1058)
- feat: Improve `UserBone` to additional defaults (#1055)
- fix: patch_user_skel (fix for #983) (#1060)
- feat: `UserAuthentication`s with skeleton patch capability (#983)
- refactor_ value for `tasks_custom_environment_handler` to new abstract class `CustomEnvironmentHandler` (#946)
- fix: f-string in `RelationalBone` introduced in #950 (#1054)
- fix: Further refactoring and fixing of `File`-module for #1046 (#1049)
- fix: Add missing import in #950 (#1048)
- refactor: Modularization of `File` (#1046)
- fix: compute for relational bones (#950)
- feat: Collect modules recursivly in `read_all_modules` (#1041)
- feat: Collect modules recursivly in `vi/config` (#995)
- fix: customize `iter_bone_value` for `NumericBone` (#1044)
- fix: Wrong f-strings introducted by #1025 (#1043)
- fix: Help and comments on `UserPassword.pwrecover` (#1042)
- feat: `clone`-action for `List` and `Tree`, recursive tree cloning (#1036)
- feat: `Skeleton.ensure_is_cloned()` (#1040)
- refactor: `Skeleton.toDB` method (#973)
- feat: Support for nested modules in `getStructure()` (#1031)
- refactor: Replace `%`-formattings by f-string (#1025)
- fix: Get rid of the catch all index behavior in vi renderer (#960)
- feat: Show project, python- and core-versions on startup (#1009)
- refactor: `Skeleton.fromDB` method (#968)
- feat: Add and improve check on root node in `Tree` prototype (#1030)
- feat: Improve translations & provide `Translation` module (#969)
- feat: Support compute for multilang and/or multiple bones (#1029)
- fix: `@property` in module causes problems during warmup (#1020)
- fix: config regression after incorrect merge 537f0e2 (#1021)
- refactor: Improved type annotations (#986)
- fix: Some more fixes for #833 (#1014)
- fix: Provide "moduleGroups" in `/vi/config` (#994)
- chore: Updating dependencies and requirements.txt
- feat: Implement `@property` support in `Skeleton`s (#1001)
- fix: Adding linter settings for flake8 as well (#998)
- feat: Refactoring and renamed `utils`, adding `utils.string.unescape` (#992)
- feat: Implement `InstancedModule` (#967)
- feat: Improved and slightly refactored `PasswordBone` (#990)
- feat: Add requirements for the memcache (#830)
- feat: Add `File.read` method (#975)
- fix: wrong conf var access (#989)
- chore: Update all requirements, bump version v3.6.0.dev3
- fix: Start explicit with `main_app` in `findBoundTask()` (#980)
- fix: Set correct stacklevel to deprecation warning on `utils.escapeString` (#981)
- fix: Admin-tool specific settings (#979)
- refactor: static skey marker (#945)
- feat: Implement migration script for new core config (#924)
- fix: `vi`-render returns wrong config (regression introduced by #833) (#977)
- fix: merge error in StringBone.singleValueFromClient
- fix: Add `try`/`except` around task emulation call (#970)
- fix: `@retry_n_times` does not work on local server during warmup (#971)
- feat: Add logging with the name of the bone where the serialization failed (#959)
- feat: Add stacklevels to `warning.warn` calls (#966)
- refactor: Replace the `replace` function with `translate` (#953)
- fix: `defaultValue` type hint in `SelectBone` (#957)
- chore: Sort and translate module names in `Rebuild Search Index` task Skeleton (#947)
- refactor: Rename `StringBone`'s `maxLength` into `max_length` (#942)
- feat: Add `min_length` to `StringBone` (#940)
- feat: use `CustomJsonEncoder` class in `json.dumps` call (#937)
- fix: invalid `conf` refactoring (#929)
- fix: Clean-up Skeletons `key` default bone (#926)
- fix: Refactor usage of `SeoKeyBone` in `Skeleton` (#927)
- feat: Provide computed `name`-bone for `Skeleton` (#925)
- feat: Add new error template with a nonce and custom image (#867)
- feat: Implement the config as a class (#833)
- feat: `utils.is_prefix`-function (#910)
- refactor: Replace `Tree.handler` by @property (#909)
- fix: Second Factor `start` (#890)
- feat: Provide `indexed`-parameter to `securitykey.create` (#886)
- fix: TimebaseOTP rename possible_user to user (#887)
- feat: `UserPrimaryAuthentication` with unified `can_handle()` (#878)
- feat: Implement `__all__` in root's `__init__` and `decorators` to support easier imports (#859)
- feat: Add missing type hints for `current` module (#871)

## [3.5.17]

- fix: Handle non-ASCII characters in username comparison (#1112)

## [3.5.16]

- chore: Dependency updates
- fix: Improvement `conf["viur.paramFilterFunction"]` (#1106)
- fix: User roles: Automatic "view" right when "edit" or "delete" is provided (#1102)

## [3.5.15]

- fix: Several improvements on `ModuleConf` (#1073)

## [3.5.14]

- fix: `current.user` unset in deferred task calls (#1067)

## [3.5.13]

- fix: `RelationalBone` locking bug (#1052)
- fix:  `_validate_request` in `tasks` (#1051)

## [3.5.12]

- feat: Provide script configuration in `ModuleConf` (#1034)
- fix: Make `UserPassword.pwrecover` ready for action-skels (#1033)

## [3.5.11]

- fix: Improve and refactor `BaseSkel.fromClient()` to handle empty/unset data (#1023)
- fix: Add check for `db.Key` in `KeyBone.singleValueFromClient` (#1008)
- fix: Provide `User.msg_missing_second_factor` customization (#1026)
- fix: Finetuning `ViurTagsSearchAdapter` defaults (#1010)
- fix: support for tasks emulator (#1004)

## [3.5.10]

- fix: handling alpha channel within thumbnail generation if icc profile is present (#1006)
- fix: Broken use of tasks emulator in combination with the app_server (#1003)
- fix: Undocumented and uninitialized `conf["viur.user.google.gsuiteDomains"]` (#1002)

## [3.5.9]

- feat: Provide `UserPassword.on_login()` hook (#987)
- fix: disable cookie's `SameSite` and `Secure` for local server (#961)

## [3.5.8]

- fix: Callable task `TaskVacuumRelations` (#963)
- fix: `exclude_from_indexes` has to be a `set` (#964)
- fix: kwargs checks must be underline (`_`) prefixed as well (#962)
- fix: Modules using `@property` crash on `_update_methods` (#952)
- fix: Support `@cache`-decorator for both functions and `Method`-instance (#948)
- fix: Invalid `maxLength` check in `StringBone` (#941)

## [3.5.7]

- fix: Update dependencies, urllib3 CVE-2023-45803 (#938)
- fix: User-module default customAction triggers require skey (#939)

## [3.5.6]

- fix: `access` in method description must not be a generator object (#936)
- fix: Always set `Secure` mode for session cookie (#931)

## [3.5.5]

- fix: Raise an `AttributeError` in case of `KeyError` in `SkeletonInstance.boneMap` (#930)
- fix: refactor `pathlist` to `path_list` (#928)
- feat: Add user admin login context (#901)

## [3.5.4]

- fix: Add `allow_empty=True` for tasks/execute (#922)
- fix: `pipenv run clean` for packaging
- docs: Improve and correct tasks docs tutorial (#915)

## [3.5.3]

- docs: Improve basics and getting started tutorials (#916)
- docs: remove old configs, fix RST-Syntax and adjustments for server->core (#913)
- docs: Fix SEO training after renaming in #800 (#912)
- docs: Improve and correct session docs (#914)
- ci: Add python 3.11 to matrix in test workflow (#917)
- chore: Downgrade urllib3 to `1.26.17` (#918)
- fix: Add `google-api-core[grpc]` and `googleapis-common-protos[grpc]` (#911)
- feat: Add a way to disable `Module.describe()` caching (#906)

## [3.5.2]

- fix: Built a standardized way for the return of errors in 2Factor (#900)
- fix: `Formmailer` expects a `skey` parameter, but it uses the `@skey` decorator (#903)
- chore: Update dependencies to latest version (#899)
- fix: Prefix `project_id` to all admin emails (#885)
- fix: Remove `@`-marker from request context destillation (#884, #888)
- fix: Downgrade debug level for emulated deferred tasks (#883)

## [3.5.1]

- fix: Accept `staticSecurityKey` from sessions created by viur-core < 3.5 (#877)
- fix: Replace unused `otpTemplate` by new `second_factor_login_template` (#876)
- fix(docs): Add and lock all docs dependencies (#875)
- fix: Remove the `style` which is reserved for template completely from the request kwargs (#870)
- fix: Re-add missing `skel.fromDB()` in `Tree.move` (#874)
- ci: Fixed codecov path

## [3.5.0]

- fix: Move warning-email "Debug mode enabled" (#869)
- fix: Add logging for raised `HTTPException` (#864)
- fix: Remove replace of `.` to `_` (#865)
- fix: Reactivate old-style `trace*CallRouting` for backward compatibility (#866)
- fix: Remove `viur.core` decorator import advise (#868)
- feat: Add `onAdd()`-hook in `User.add()` method (#863)
- fix: Include `requirements.txt` in dist wheel again (#862)
- fix: Additional fixing for `@skey(allow_empty=True)` (#861)
- fix: Re-include `templates/` folder as data-files (#858)
- fix: For #850, return skel in transaction (#857)
- fix: `html.Render.getTemplateFileName()` should be deterministic (#855)
- fix: Updating admin info stuff (#852)
- fix: @skey-requirement determination and `/user/verify` (#850)
- fix: Customizable template name for `second_factor_choice` (#845)
- fix: Clean-up user/view and user/edit with "self" (#848)
- fix: For #842, use `self.kwargs` for list parsing (#849)
- fix: mixed up and blurred methods and concepts in User.otp (#846)
- fix: Replace call to `utils.getCurrentUser()` (#847)
- fix: import qrcode's element with an alias (#844)
- refactor: Refactor `Router` & collect context-variables to `current.request.get().context` (#842)
- feat: Second factor OTP login using Authenticator App (#578)
- fix: Add default value for `token`-parameter in `GoogleAccount.login()` (#843)
- feat: Avoid multiple CSRF-security-key validation (#841)
- refactor: Use `parse_bool()` for bool Method type annotations (#840)
- feat: Implement `utils.parse_bool` (#838)
- feat: Extend `Method` to examine function signature and parse type annotations (#837)
- refactor: Prototype action functions (#831)
- refactor: Some clean-up on #800 (#828)
- feat: Add `secret` module to access values from GC secret manager (#815)
- fix: `Method.__name__` improves #800 (#827)
- fix: Add missing import on #800 (#826)
- feat: Implement a new `Module`/`Method` concept with new decorators (#800)
- feat: Implement `retry_n_times` decorator (#655)
- refactor: Refactor password recovery process in stock `User`-module (#682)
- chore: Update pipenv and requirements.txt (#824)
- fix: Update `PasswordBone`s test_threshold and its structure rendering  (#823)
- fix: `renderEditForm` failed when `ignore` or `bone` was None (#819)
- fix: `Tree.getRootNode` failed when parentrepo was None (#818)
- feat: custom actions for user maintenance and debug triggers (#712)
- feat: Add `bones` parameter for `renderEditForm` (#812)
- refactor: User-module `TimeBasedOTP` (#802)
- feat: Implement natural sorting in `StringBone` (#809)
- feat: Implement a `PeriodicTask` to check the remaining SIB email quota (#808)
- chore: Upate viur-datastore (#814)
- fix: Add 'session_bound=False' for the skey during email verification (#810)
- fix: docs configuration after #804 (#807)
- refactor: Package and folder layout (#804)
- refactor: Changed package folder layout
- fix: pillow replaces `Image.ANTIALIAS` by `Image.LANCZOS`
- fix: guessTimeZone() fails with Python 3.11 (#789)
- feat: Make recipients for `sendEMailToAdmins` configurable (#798)
- test: Update test-suite Pipfile and add tests for `DateBone` (#797)
- refactor: Improving `DateBone.singleValueFromClient()` (#733)
- refactor: `singleValueFromClient` with type hints and docstrings (#685)
- docs: fixed all Auto-API build Errors (#783)
- feat: Compute `creationdate` and `changedate` using the new `compute`-feature (#785)
- fix: Add `Count` to db.__all__ (#792)
- feat: Improve `BaseBone._compute` function (#786)
- docs(build): set sphinx to an older version (as in the Pipfile) to get the build working again (#784)
- feat: Add `compute`-feature to `BaseBone` (#639)
- docs: Improve type hints in sphinx (#746)
- docs: fixed toctree problems (#781)
- docs: Tutorials for preliminaries and initial setup (#765)
- feat: Extend User module to built-in role system (#736)
- feat: Rewrite of session-based securitykeys (#764)
- chore: Support for Python 3.11 (#767)
- perf: Avoid structure rendering in JSON render list (#774)
- feat: Delete old pending `FileSkeletons` (#739)
- feat: Add search for error template in `html/error` (#658)
- fix: `File.getUploadURL` with HttpExceptions (#743)
- feat: Set `cls` to `CustomJsonEncoder` in Jinja's `json.dumps_kwargs` (#744)
- fix: __undefined to _undefined (#737)
- fix: Remove leading `Subject: ` from task notify emails (#740)
- fix: readd StringBone type (#738)
- chore: Rename `__systemIsIntitialized_` into `__system_initialized` (#730)
- chore: Rename `__undefindedC__` into `__undefined` (#731)
- chore: Rename all `rawValue`-parameters to just `value` (#732)
- docs: Documentation for entire `bones`-module (#723)
- docs: Add more selectors to theme.css to list styling from latest rdt theme (#729)
- docs: Watch the normal python code path in the doc build watcher too (#728)
- docs: Set language in readthedocs config and add jQuery (#721)
- docs: removed hierarchyBone, changed to Python 3.10+ and removed wiki and community landing page (#707)
- fix: `CredentialBone` without escaping (#702)
- chore: Improve `StringBone` (#714)

## [3.4.8]

- chore: Update viur-datastore to 1.3.11 (#814)

## [3.4.7]

- chore: Update viur-datastore to 1.3.10 (#805)

## [3.4.6]

- fix(seo): Incoming url is compared wrong (#801)

## [3.4.5]

- fix: Add missing fallback for `NumericBone.refresh()` destroying valid data (#793)
- fix: `getCurrentUser()` should clone `current.user` for use with Jinja (#791)
- fix: Extend MetaBaseSkel reserved keywords to "structure" (#788)
- chore: Reject pointless `BooleanBone(multiple=True)` (#773)

## [3.4.4]

- chore: Update dependencies (#762)
- fix: Missing german translation for "password too short" message (#763)
- fix: ensure the correct default defaultValue of a multiple/multi-lang `BooleanBone` (#759)
- fix: Move super-call in `JsonBone.__init__()` to the begin (#758)

## [3.4.3]

- fix: #747 broke vi-renderer

## [3.4.2]

- fix: Fixes TypeError when password is unset (#748)
- fix: `DateBone.fromClient()` should regard tzinfo (#749)
- feat/fix: Allow `duration` argument for skey (#751)
- fix: `CredentialBone` without escaping (#702) (#750)
- fix: Add path_list to the __init__ of BrowseHandler (#747)

## [3.4.1]

- fix: enable to serialize complex custom config structures (#735)

## [3.4.0]

- fix: SelectBone `defaultValue` type annotation (#719)
- fix: comparison in `SelectBone.singleValueFromClient` (#726)
- fix: Jinja rendering for SelectBones using Enums (#720)
- fix: Use static handler "tree.simple.file" in File (#717)
- fix: Check for "status" in `User.onEdited` (#722)
- chore: Conventional commits and clarifications (#692)
- fix: Improvements and clarifications on version string (#706)
- security: Ensure active status in authenticateUser (#710)
- fix: bump viur-datastore to 1.3.9 (#708)
- fix: Run render_structure recursively on "using" and "relskel" (#705)
- feat: Implement naive mode for `DateBone` (#667)
- fix: SkelList.get_orders must be in the `__slots__` (#703)
- chore: Bump viur-datastore to 1.3.8 (#700)
- feat: Allow `Enum` for `SelectBone`-values and implement `User`s status as `Enum`  (#683)
- fix: Keep filename synchronous in both skeleton and blob (#699)
- refactor: Re-implement password encoding using Python's `hashlib` and `secrets` module (#680)
- fix: continue thumbnailing when image is broken (#697)
- feat: Inject "sortindex" attribute to bone structure (#698)
- fix: ignore downloadUrls without signature (#696)
- refactor: Replace `doClear*` by `DeleteEntitiesIter` (#694)
- fix: Update URL to viur.dev in error.html (#695)
- feat: Add `manage` access right (#693)
- feat: UserSkel improvements (`firstname`, `lastname`, `sync`) and Google Auth user information synchronization (#677)
- fix: Return JSON-encoded response for internal server errors too (#690)
- refactor: rename `Skeleton.toDB()`s `clearUpdateTag` into `update_relations` (#688)
- feat: Support JSON Schema validation for `JsonBone` (#657)
- feat: Implement `script` system-module for Scriptor tree (#664)
- fix: Capitalize internal classes to be PEP8 compliant (#681)
- fix: `viewSkel()`: It's a member of the user module, not the auth-provider (#674)
- feat: Improve `PasswordBone` parametrization (#619)
- fix: Add `RelationalUpdateLevel` to__all__ (#675)
- fix: spelling of "readonly" in renderEditForm (#670)
- fix: Add structure for numericBone (#672)
- fix: Fallback to `SkelModule` as replacement for `BasicApplication` (#665)
- refactor: `securitykey` module (#656)
- feat: Improve Cloud Tasks creation in `CallDeferred` and `QueryIter` (#654)
- refactor: DateBone: Refactored test if to use guessTimeZone into guessTimeZone itself (#644)
- feat: `current`-module to handle ContextVars, new `current.user` ContextVar (#635)
- feat: Move structure dict rendering from the renders into the bones (#637)
- feat: Add `admin_config` to UserSkel (#636)
- remove: session change in validateSecurityKey (#645)
- feat: Add `conf["viur.dev_server_cloud_logging"]` (#638)
- fix: module import in formmailer, introduced in #611 (#640)
- refactor: Substitute `BaseApplication` by `Module` and `SkelModule` prototypes (#611)
- refactor: Cleaning up the `session`-module (#544)
- fix: Implement a refresh method in the `NumericBone` (#617)
- feat: Render JSON-encoded error message on Exception raise in `/json` or `/vi` pathes (#614)
- refactor: Improvements for User module (#620)
- refactor: Make MetaBaseSkel.generate_bonemap available (#621)
- feat: Add `JsonBone` (#558)
- fix: Fixes a deprecation warning introduced by #582 (#613)
- refactor: Move projectBasePath and coreBasePath (#582)
- feat: Provide colorized local debug (#592)
- fix: added back kindName for userSkel (#600)
- fix: Improving MetaBaseSkel.fill_bonemap_recursive (#601)
- fix: `DateBone(localize=True)` becomes default setting (#595)
- refactor: Code clean-up for core user module (#591)
- feat: Improve the linter workflow: Use error annotations (#581)

## [3.3.5]

- Fix: Copy TextBone `_defaultTags` in `ModuleConfSkel` (#628)

## [3.3.4]

- Bump viur-datastore from 1.3.6 to 1.3.7 (#627)
- Fix: Reset renderPreparation in renderEmail (#625)
- Fix: `flushCache` used ViUR2-call to decode str-encoded key (#624)
- Fix: Use editSkel() in Tree edit/delete (#610)

## [3.3.3]

- Fix growing instance's Request header (#609)
- Provide `defaultvalue` in bone structure (#608)
- Refactoring `render.vi.getStructure` (#607)
- Change metaserver zone-request into region-request (#606)

## [3.3.2]

- Bump requirement certifi==2021.10.8 (#588)
- Bump setuptools from 62.0.0 to 65.5.1 (#602)
- Bump viur-datastore from 1.3.5 to 1.3.6 (#603)
- Fix stacklevel parameter for more precise deprecation messages (#596)
- Export RelationalUpdateLevel with viur.core.bones (#599)

## [3.3.1]

- Fixed user module renderer calls from password recovery (#597)
- Fixed path of index.yaml in packaged version (#590)

## [3.3.0]

- Fixed `import logging` must stay behind other imports in `__init__.py` (#573)
- Added distinctive type `select.country` for `SelectCountryBone` (#575)
- Added `Conf`-class to be used by global `conf`-variable (#567)
- Removed unused keys from `conf`: `conf["viur.capabilities"]`, `conf["viur.db.caching"]` and `apiVersion`
- Added system-module `ModuleConf` (#551, #577)
- Added `indexed`-flag in bone structures (#568)
- Renamed `utils.projectID` to `conf["viur.instance.project_id"]` (#562)
- Renamed `utils.isLocalDevelopmentServer` to `conf["viur.instance.is_dev_server"]` (#562)
- Changed default conf settings for `conf["viur.render.json.downloadUrlExpiration"]` and `conf["viur.render.json.downloadUrlExpiration"]` to `None` (#552)
- **BREAKING**: Renamed `conf["viur.downloadUrlFor.expiration"]` into `conf["viur.render.html.downloadUrlExpiration"]` (#552)
- Fixed HTTP reason phrase not be translated according to RFC2616 (#549)
- Updated dependency `viur-datastore` from 1.3.2 to 1.3.5 (#563, #576)
- Updated dependency `pillow` from 9.1.1 to 9.3.0 (#560)
- Added `is_deferred` flag to `currentRequest` for determination if a request runs deferred (#556)
- Added fine-grained `required`-flag to `BaseBone` to specify requirement for specific languages (#511)
- Added PEP-8 linting and push action (#554, #545, #543, #539, #540, #504)
- Removed obsolete `skey == ""` check from add/edit methods (#548)
- Refactored `getReferencedBlobs` and `getSearchTags` (#528)
- Fixed `utils.sanitizeFileName` to quote non-ASCII-characters in filename (#547)
- Refactored strings to be accepted as `True` values of booleans defined in `conf["viur.bone.boolean.str2true"]` (#533)
- Added support for custom Jinja tests (#532)
- Dependency upgrade readthedocs to v2 (#535)
- Added replaceable image deriver (#512)
- Removed obsolete methods getSearchDocumentFields (#527)
- Added enforce use of Python>=3.10 (#525)
- Add `RelationalUpdateLevel` (`Enum`) (#523, #534)
- Fixed check and reporting for `conf["viur.maxPostParamsCount"]` (#526)
- Fixed and refactored internally used `__reserved_keywords` (#529)
- Removed default logging handler which caused redundant logging output on local dev app server (#521)
- Fixed updateRelations to use `skel.refresh()` (#524)
- Refactored and cleaned up CallDeferred (#513)
- Added project zone retrieval by `metadata.google.internal` (#519)
- Added bone classes to `bones.__all__` (#522)
- Added automatic hmac-key creation for `conf["viur.file.hmacKey"]` (#516)
- Added `isEmpty`-function for StringBone (#514)
- Refactoring default renders for HTML/JSON/XML (#494)
- Fixed UNB Task and add Logging (#508)
- Fixed `generateOtps` function to work on python3 (#509)
- Added `SpatialBone` bounds checking and use `float` instead of `int` (#507)
- Refactored `fieldPath` for more precisely error reporting (#505)
- Added optional key existence check to `KeyBone` (#497)
- Fixed `translate` to explicitly cast non-str-values to str (#501)
- Added `maxLength` for `StringBone` (#500)
- Fixed max-value for `SortIndexBone` (#499)
- Fixed and improved system translations (#491)
- Added valid mime types to the bone structure (#498)
- Removed unused functions from renderers (#492)
- Added several improvements to KeyBone (`allowed_kinds`-flag, use of `singleValueFromClient`) (#493)
- Fixed `Skeleton.toDB()` to use the skeleton's class for instantiation (#487)
- Added `Skeleton.__len__()` to allow for `len(skel)` (#488)

## [3.2.4]

- Fix broken multi-language relations (#515)
- Bump protobuf from 3.20.1 to 3.20.2 (#517)
- Bump protobuf from 3.20.1 to 3.20.2 in /tests (#518)

## [3.2.3]

- Fixed setup.py requirements extraction to respect conditionals
- Fixed getReferencedBlobs of TextBone so it allows multiple=True data to be saved (#490)
- Updated viur-datastore to v1.3.2

## [3.2.2]

- Updated viur-datastore to v1.3.1

## [3.2.1]

-  Fixing invalid datetime (de)serialization for tasks (#484)

## [3.2.0]

- Added [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Use setuptools' install_requires from requirements.txt (#475)
- Implement `errors.TooManyRequests` exception (#463)
- Improved logging to cope with the new logviewer (#461)
- Added ratelimit to login with username/password (#455)
- Providing a `SortIndexBone` (#446, #453)
- Unit test suite starting with bones (#432, #466)
- Ported `IndexMannager` (sic!) and renamed to `Pagination` (#481)
- Hint when `conf["viur.debug.traceExceptions"]` is set (#480)
- Customizable ViurTagsSearchAdapter (#474)
- Use of 4-spaces instead of tabs for PEP8-conformity (#470)
- Remove unused parameter in doClearSessions (#468)
- Improved logging to cope with the new logviewer (#461)
- Improve docstrings and type hints (#458)
- Add support for `Literal` type annotations in processTypeHint (#457)
- Fix docs logo and improve maintainability of CSS (#445)
- Fixing file module (#454)
- Remove keysOnly argument from some queries and remove unused cursor (#449)
- Remove the unused cursor parameter in doClearSKeys (#438)
- PEP8-compliant naming of Bone classes (#435, #452, #471)
- Fixed missing `import copy` in KeyBone (#482)
- Fixing empty string routing to exposed functions (#479)
- Allow removing a bone in a subclass by setting it to None (#472)
- Fix downloadURLs with special characters `(`, `)` or `=` inside of filenames (#467)
- Fixed uploading files using pre-signed calls to getUploadURL (#465)
- Fixed restoring relations in edit if the referenced entity has been deleted (#460)
- Fixed seoKey handling in skeletons and fixed seoURLtoEntry (#459)
- Use of original filename when a file is downloaded (#451)
- Fixed treeNodeBone enforcing "_rootNode" suffix on it's kind (#444)
- Fixed required=True bones could still be set empty if omitted from the postdata (#440)
- Removed dbtransfer and its usage (#477)

## [3.1.4]

- Fix unused language parameter of `utils.seoUrlToEntry()` (#439)
- Subdependencies updated (#442)
- Remove class `errors.ReadFromClientError`. Replaced by the new dataclass `bones.bone.ReadFromClienError`.  (#437, #443)

## [3.1.3]

- Re-enabled getEmptyValueFunc-parameter for baseBone (without mispelling)
- Fixed textBone to be indexed=False by default
- Cleaned up some code in baseBone.__init__()

## [3.1.2]

- Manage version number in `version.py` for usage both as `__version__` and in setup.cfg (#430)
- Refactoring all bone-related `__init__` functions (#426)

## [3.1.1]

- Updated viur-datastore to v1.2.2
- Serializing stringBones with languages without prior fromClient call (#421)
- Fixed seoKeyBone failing to serialize if no languages has been set on the project (#422)

## [3.1.0]

- `viur.db.engine` config variable to inject different database drivers
- `viur.render.json.downloadUrlExpiration` config variable to specifiy the expiration of downloadUrls generated by JSON render
- Global jinja2 function "translate" for instances where compile-time resolving is not possible
- Passing getEmptyValue() in the structure definition in json-render
- Support for srcsets in textBone
- `language` paramater in `BaseSkeleton.setBoneValue()`
- Support for pypi packaging
- Re-Added translation() jinja2 function
- get() function to skeleton
- Support for overriding the fileName under wich a blob will be downloaded
- Implement baseSkel for all module prototypes (#378)
- Replaced viur.core.db by viur-datastore (#400)
- selectBone() values accept for list, tuple or callable (#390)
- Improve SEO url integration: refactoring and redirect from old keys to the current
- Allow sec-fetch-site=same-site on local development server
- Set parentnode and parentrepo before fromClient() (#402)
- files embedded in textBones don't expire anymore and get correctly locked
- Several issues in randomSliceBone
- Recursive deletion in modules/file.py
- deleteRecursive function in tree-prototype
- killSessionByUser function
- Fixes on the Tree prototype (#381)
- Fixed deferred calls with _countdown set failing when called from a cronjob (#403)
- Fixed unique=True on multiple=True relationalBones (#401)
- `setBoneValue` works now for multiple and (multiple and language) bones (#410)
- default `defaultValue` for multiple and language `selectBone`
- randomSliceBone with limit=1 returning no result
- ratelimit module
- setBoneValue to allow setting back to empty
- Adding unique=True to existing skeletons
- Logins with second factor
- conf['viur.debug.traceQueries'] flag. It has to be set on the viur-datastore config (viur.core.db.config["traceQueries"]).
- the unused `skel` parameter from singleValueUnserialize

## [3.0.3]

- child-src to addCspRule in securityheaders
- Running two deferred tasks inside the same request

## [3.0.2]

- extendCsp function for overriding the CSP-Header on a per-request basis
- support for nonces and hashes in CSP-Rules
- Supply version_id in logging entries
- Default CSP-Rules needed for login with Google have been narrowed
- Rebuilding file dervies if the file is being referenced in relations
- Distinct-filters being ignored in datastore queries
- Queries that return more than 300 entities with active dbaccelerator


## [3.0.1]

- Added validations to catch invalid recipient addresses early in sendEmail
- 'connect-src': self and 'upgrade-insecure-requests' CSP directives by default
- versionHash and appVersion variables to utils and jinja2 render
- The ability to import blobs that have been copied client-side from the old (non cloud-storage) blobstore
- Support for custom colorprofiles in thumbnails
- [Breaking] srcSetFor function in jinja2 now needs a list with or height instead of deriving from groups
- Replaced *.ggpht.com and *.googleusercontent.com CSP directives by storage.googleapis.com
- Migrated Login with Google from Google Sign-In to Identity Services
- AdminInfo for tree modules without a leaf skel
- Referencing viurCurrentSeoKeys in relationalBones
- Helptext support in Jinja2 translation extension
- Bones with different languages can now be tested with {% if skel["bone"] %} as expected
- Querying by keybones with a list of keys
- Several bugs regarding importing data from an ViUR2 instance
- Correctly exclude non-indexed but translated bones from the datastore index
- Reenabled changelist evaluation in updateRelations
- Thumbnailer is now ignoring images PIL cannot load (eg SVGs)
- Internals resorting of values in selectBone. They will be shown in the order specified

## [3.0.0]

- Rewritten to run on Python >= 3.7
- Blobstore has been replaced with cloud store
- Serving-URLs are not supported any more. Use the derive-function from fileBones instead
- The deferred API is now based on cloud tasks
- Login with google is now based on oAuth and must be configured in the cloud console
- Support for appengine.mail api has been removed. Use the provided Send in Blue transport (or any other 3rd party) instead
- The hierarchy and tree prototype have been merged
- Support for translation-dictionaries shipped with the application has been removed. Use the viur-translation datastore kind instead
- The cache (viur.core.cache) is now automatically evicted in most cases based on entities accessed / queries run.
- Memcache support. Caching for the datastore is not supported anymore
- Full support for the dev_appserver. Now a gcp project is required for datastore/cloud store access

[develop]: https://github.com/viur-framework/viur-core/compare/main...develop
