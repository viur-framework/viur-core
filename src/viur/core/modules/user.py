import abc
import contextvars
import datetime
import enum
import fnmatch
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
import urllib.parse
import warnings
from http.cookies import SimpleCookie

import user_agents

import pyotp
import base64
import dataclasses
import typing as t
from google.auth.transport import requests
from google.oauth2 import id_token

from viur.core import (
    conf, current, db, email, errors, i18n,
    securitykey, session, skeleton, tasks, utils, Module
)
from viur.core.decorators import *
from viur.core.bones import *
from viur.core.bones.password import PBKDF2_DEFAULT_ITERATIONS, encode_password
from viur.core.prototypes.list import List
from viur.core.ratelimit import RateLimit
from viur.core.securityheaders import extendCsp
from viur.core.session import Session


class Status(enum.IntEnum):
    """Status enum for a user

    This is an IntEnum, so it is comparable with plain ints as well as with
    other IntEnum classes of the same values, e.g. when a project defines its
    own Status enum to add custom status values to a subclassed UserSkel:

    class Status(enum.IntEnum):
        UNSET = 0
        WAITING_FOR_EMAIL_VERIFICATION = 1
        WAITING_FOR_ADMIN_VERIFICATION = 2
        DISABLED = 5
        ACTIVE = 10
        PENDING_REVIEW = 15  # custom, project-specific status

    class UserSkel(user.UserSkel):
        status = SelectBone(
            ...,
            values=Status,
            defaultValue=Status.ACTIVE,
        )
    """

    UNSET = 0  # Status is unset
    WAITING_FOR_EMAIL_VERIFICATION = 1  # Waiting for email verification
    WAITING_FOR_ADMIN_VERIFICATION = 2  # Waiting for verification through admin
    DISABLED = 5  # Account disabled
    ACTIVE = 10  # Active


class UserSkel(skeleton.Skeleton):
    kindName = "user"  # this assignment is required, as this Skeleton is defined in viur-core (see #604)

    name = EmailBone(
        descr="E-Mail",
        required=True,
        readOnly=True,
        caseSensitive=False,
        searchable=True,
        unique=UniqueValue(UniqueLockMethod.SameValue, True, "Username already taken"),
        tags=("personal", "identifier", "contact"),
    )

    firstname = StringBone(
        descr="Firstname",
        searchable=True,
        tags="personal",
    )

    lastname = StringBone(
        descr="Lastname",
        searchable=True,
        tags="personal",
    )

    roles = SelectBone(
        descr=i18n.translate("viur.core.modules.user.bone.roles", defaultText="Roles"),
        values=conf.user.roles,
        required=True,
        multiple=True,
        # fixme: This is generally broken in VIUR! See #776 for details.
        # vfunc=lambda values:
        #     i18n.translate(
        #         "user.bone.roles.invalid",
        #         defaultText="Invalid role setting: 'custom' can only be set alone.")
        #     if "custom" in values and len(values) > 1 else None,
        defaultValue=list(conf.user.roles.keys())[:1],
    )

    access = SelectBone(
        descr=i18n.translate("viur.core.modules.user.bone.access", defaultText="Access rights"),
        type_suffix="access",
        values=lambda: {
            right: i18n.translate(f"viur.core.modules.user.accessright.{right}", defaultText=right)
            for right in sorted(conf.user.access_rights)
        },
        multiple=True,
        params={
            "readonlyIf": "'custom' not in roles"  # if "custom" is not in roles, "access" is managed by the role system
        },
    )

    status = SelectBone(
        descr=i18n.translate("viur.core.modules.user.bone.status", "Account status"),
        values=Status,
        translation_key_prefix="viur.core.user.status.",
        defaultValue=Status.ACTIVE,
        required=True,
    )

    lastlogin = DateBone(
        descr="Last Login",
        readOnly=True,
        tags=("personal", "technical"),
    )

    admin_config = JsonBone(  # This bone stores settings from the admin
        descr="Config for the User",
        visible=False,
    )

    def __new__(cls, *args, **kwargs):
        """
        Constructor for the UserSkel-class, with the capability
        to dynamically add bones required for the configured
        authentication methods.
        """
        for provider in conf.main_app.vi.user.authenticationProviders:
            assert issubclass(provider, UserPrimaryAuthentication)
            provider.patch_user_skel(cls)

        for provider in conf.main_app.vi.user.secondFactorProviders:
            assert issubclass(provider, UserSecondFactorAuthentication)
            provider.patch_user_skel(cls)

        cls.__boneMap__ = skeleton.MetaBaseSkel.generate_bonemap(cls)
        return super().__new__(cls, *args, **kwargs)

    @classmethod
    def write(cls, skel, *args, **kwargs):
        # Roles
        if skel["roles"] and "custom" not in skel["roles"]:
            # Collect access rights through rules
            access = set()

            for role in skel["roles"]:
                # Get default access for this role
                access |= conf.main_app.vi.user.get_role_defaults(role)

                # Go through all modules and evaluate available role-settings
                for name in dir(conf.main_app.vi):
                    if name.startswith("_"):
                        continue

                    module = getattr(conf.main_app.vi, name)
                    if not isinstance(module, Module):
                        continue

                    roles = getattr(module, "roles", None) or {}
                    rights = roles.get(role, roles.get("*", ()))

                    # Convert role into tuple if it's not
                    if not isinstance(rights, (tuple, list)):
                        rights = (rights, )

                    if "*" in rights:
                        for right in module.accessRights:
                            access.add(f"{name}-{right}")
                    else:
                        for right in rights:
                            if right in module.accessRights:
                                access.add(f"{name}-{right}")

                                # special case: "edit" and "delete" actions require "view" as well!
                                if right in ("edit", "delete") and "view" in module.accessRights:
                                    access.add(f"{name}-view")

            skel["access"] = list(access)

        # Only root may make an account root, also through the access rights derived from its roles above. Without a
        # current user (startup, tasks) this is not checked.
        user_module = conf.main_app.vi.user
        if (
            current.user.get()
            and not user_module.can_manage(skel)
            and not ((stored := skel["key"] and db.get(skel["key"])) and user_module.is_root(stored))
        ):
            raise errors.Forbidden("Only root may grant root access")

        return super().write(skel, *args, **kwargs)


_is_cloning: contextvars.ContextVar[bool] = contextvars.ContextVar("user-cloning", default=False)
"""Set while User.clone runs, so that canEdit can tell a clone from an edit."""


class UserAuthentication(Module, abc.ABC):
    @property
    @abc.abstractstaticmethod
    def METHOD_NAME() -> str:
        """
        Define a unique method name for this authentication.
        """
        ...

    @property
    @abc.abstractstaticmethod
    def NAME() -> str:
        """
        Define a descriptive name for this authentication.
        """
        ...

    @property
    @staticmethod
    def VISIBLE(cls) -> bool:
        """
        Defines if the authentication method is visible to the user.
        """
        return True

    def __init__(self, moduleName, modulePath, userModule):
        super().__init__(moduleName, modulePath)
        self._user_module = userModule
        self.start_url = f"{self.modulePath}/login"

    def can_handle(self, skel: skeleton.SkeletonInstance) -> bool:
        return True

    @classmethod
    def patch_user_skel(cls, skel_cls: skeleton.Skeleton):
        """
        Allows for an UserAuthentication to patch the UserSkel
        class with additional bones which are required for
        the implemented authentication method.
        """
        ...


class UserPrimaryAuthentication(UserAuthentication, abc.ABC):
    """Abstract class for all primary authentication methods."""
    registrationEnabled = False

    @abc.abstractmethod
    def login(self, *args, **kwargs):
        ...

    def next_or_finish(self, skel: skeleton.SkeletonInstance):
        """
        Hook that is called whenever the primary authentication was successful.

        It runs **before** the second factor. Don't change the account here (e.g. a password change after the first
        login), as the second factor is not checked yet; use :meth:`finish_authentication` for that.
        """
        return self._user_module.continueAuthenticationFlow(self, skel["key"])

    def finish_authentication(self, skel: skeleton.SkeletonInstance):
        """
        Hook that is called once all factors of the authentication succeeded, right before the login.

        This is the place for further steps that change the account, e.g. change a password after the first login.
        The default completes the login. An override that renders such a step instead must complete the login later
        with ``self._user_module.authenticateUser(skel["key"])`` and has to remember in the session itself that this
        account has passed all factors.

        :param skel: The UserSkel of the authenticated account.
        """
        return self._user_module.authenticateUser(skel["key"])


class UserPassword(UserPrimaryAuthentication):
    METHOD_NAME = "X-VIUR-AUTH-User-Password"
    NAME = "Username & Password"

    registrationEmailVerificationRequired = True
    registrationAdminVerificationRequired = True

    verifySuccessTemplate = "user_verify_success"
    verifyEmailAddressMail = "user_verify_address"
    verifyFailedTemplate = "user_verify_failed"
    passwordRecoveryMail = "user_password_recovery"
    passwordRecoverySuccessTemplate = "user_passwordrecover_success"
    passwordRecoveryTemplate = "user_passwordrecover"

    # The default rate-limit for password recovery (10 tries each 15 minutes)
    passwordRecoveryRateLimit = RateLimit("user.passwordrecovery", 10, 15, "ip")

    # Limit (invalid) login-retries to once per 5 seconds
    loginRateLimit = RateLimit("user.login", 12, 1, "ip")

    @classmethod
    def patch_user_skel(cls, skel_cls):
        """
        Modifies the UserSkel to be equipped by a PasswordBone.
        """
        skel_cls.password = PasswordBone(
            readOnly=True,
            visible=False,
            params={
                "category": "Authentication",
            },
        )

    class LoginSkel(skeleton.RelSkel):
        name = EmailBone(
            descr="E-Mail",
            required=True,
            caseSensitive=False,
        )
        password = PasswordBone(
            required=True,
            test_threshold=0,
            tests=(),
            raw=True,
        )

    class LostPasswordStep1Skel(skeleton.RelSkel):
        name = EmailBone(
            descr="E-Mail",
            required=True,
        )

    class LostPasswordStep2Skel(skeleton.RelSkel):
        recovery_key = StringBone(
            descr="Recovery Key",
            required=True,
            params={
                "tooltip": i18n.translate(
                    key="viur.core.modules.user.userpassword.lostpasswordstep2.recoverykey",
                    defaultText="Please enter the validation key you've received via e-mail.",
                    hint="Shown when the user needs more than 15 minutes to paste the key",
                ),
            }
        )

    class LostPasswordStep3Skel(skeleton.RelSkel):
        # send the recovery key again, in case the password is rejected by some reason.
        recovery_key = StringBone(
            descr="Recovery Key",
            visible=False,
        )

        password = PasswordBone(
            descr="New Password",
            required=True,
            params={
                "tooltip": i18n.translate(
                    key="viur.core.modules.user.userpassword.lostpasswordstep3.password",
                    defaultText="Please enter a new password for your account.",
                ),
            }
        )

    @exposed
    @force_ssl
    @force_post(params=("name", "password"))
    @skey(allow_empty=True)
    def login(self, **kwargs):
        # Obtain a fresh login skel
        skel = self.LoginSkel()

        # Read required bones from client
        if not (kwargs and skel.fromClient(kwargs)):
            return self._user_module.render.render("login", skel)

        self.loginRateLimit.assertQuotaIsAvailable()

        # query for the username. The query might find another user, but the name is being checked for equality below
        name = skel["name"].lower().strip()
        user_skel = self._user_module.baseSkel()
        user_skel = user_skel.all().filter("name.idx >=", name).getSkel() or user_skel

        # extract password hash from raw database entity (skeleton access blocks it)
        password_data = (user_skel.dbEntity and user_skel.dbEntity.get("password")) or {}
        iterations = password_data.get("iterations", 1001)  # remember iterations; old password hashes used 1001
        password_hash = encode_password(skel["password"], password_data.get("salt", "-invalid-"), iterations)["pwhash"]

        # now check if the username matches
        is_okay = secrets.compare_digest((user_skel["name"] or "").lower().strip().encode(), name.encode())

        # next, check if the password hash matches
        is_okay &= secrets.compare_digest(password_data.get("pwhash", b"-invalid-"), password_hash)

        if not is_okay:
            # Set error to all required fields
            for name, bone in skel.items():
                if bone.required:
                    skel.errors.append(
                        ReadFromClientError(
                            ReadFromClientErrorSeverity.Invalid,
                            i18n.translate(
                                key="viur.core.modules.user.userpassword.login.failed",
                                defaultText="Invalid username or password provided",
                            ),
                            name,
                        )
                    )

            self.loginRateLimit.decrementQuota()  # Only failed login attempts will count to the quota
            return self._user_module.render.render("login", skel)

        # check if iterations are below current security standards, and update if necessary.
        if iterations < PBKDF2_DEFAULT_ITERATIONS:
            logging.info(f"Update password hash for user {name}.")
            # re-hash the password with more iterations
            # FIXME: This must be done within a transaction!
            user_skel["password"] = kwargs["password"]  # will be hashed on serialize
            user_skel.write(update_relations=False)

        return self.next_or_finish(user_skel)

    @exposed
    def pwrecover(self, recovery_key: str | None = None, skey: str | None = None, **kwargs):
        """
            This implements a password recovery process which lets users set a new password for their account,
            after validating a recovery key sent by email.

            The process is as following:

            - The user enters the registered email adress (not validated here)
            - A random code is generated and stored as a security-ke, then sendUserPasswordRecoveryCode is called.
            - sendUserPasswordRecoveryCode will run in the background, check if we have a user with that name
              and send a link with the code. It runs as a deferred task so no information if a user account exists
              is being leaked.
            - If the user received an email, the link can be clicked to set a new password for the account.

            To prevent automated attacks, the first step is guarded by limited calls to this function to 10 actions
            per 15 minutes. (One complete recovery process consists of two calls).
        """
        self.passwordRecoveryRateLimit.assertQuotaIsAvailable()
        current_request = current.request.get()

        if recovery_key is None:
            # This is the first step, where we ask for the username of the account we'll going to reset the password on
            skel = self.LostPasswordStep1Skel()

            if (
                not kwargs
                or not current_request.isPostRequest
                or not skel.fromClient(kwargs)
            ):
                return self._user_module.render.render(
                    "pwrecover", skel,
                    tpl=self.passwordRecoveryTemplate,
                )

            # validate security key
            if not securitykey.validate(skey):
                raise errors.PreconditionFailed()

            self.passwordRecoveryRateLimit.decrementQuota()

            recovery_key = securitykey.create(
                duration=datetime.timedelta(minutes=15),
                key_length=conf.security.password_recovery_key_length,
                user_name=skel["name"].lower(),
                session_bound=False,
            )

            # Send the code in background
            self.sendUserPasswordRecoveryCode(
                skel["name"], recovery_key, current_request.request.headers["User-Agent"]
            )

            # step 2 is only an action-skel, and can be ignored by a direct link in the
            # e-mail previously sent. It depends on the implementation of the specific project.
            return self._user_module.render.render(
                "pwrecover", self.LostPasswordStep2Skel(),
                tpl=self.passwordRecoveryTemplate,
            )

        # in step 3
        skel = self.LostPasswordStep3Skel()

        # reset the recovery key again, in case the fromClient() fails.
        skel["recovery_key"] = str(recovery_key).strip()

        # check for any input; Render input-form again when incomplete.
        if (
            not kwargs
            or not current_request.isPostRequest
            or not skel.fromClient(kwargs, ignore=("recovery_key",))
        ):
            return self._user_module.render.render(
                "pwrecover", skel,
                tpl=self.passwordRecoveryTemplate,
            )

        # validate security key
        if not securitykey.validate(skey):
            raise errors.PreconditionFailed()

        if not (recovery_request := securitykey.validate(recovery_key, session_bound=False)):
            raise errors.PreconditionFailed(
                i18n.translate(
                    key="viur.core.modules.user.passwordrecovery.keyexpired",
                    defaultText="The recovery key is expired or invalid. Please start the recovery process again.",
                    hint="Shown when the user needs more than 15 minutes to paste the key, or entered an invalid key."
                )
            )

        self.passwordRecoveryRateLimit.decrementQuota()

        # If we made it here, the key was correct, so we'd hopefully have a valid user for this
        user_skel = self._user_module.viewSkel().all().filter("name.idx =", recovery_request["user_name"]).getSkel()

        if not user_skel:
            raise errors.NotFound(
                i18n.translate(
                    key="viur.core.modules.user.passwordrecovery.usernotfound",
                    defaultText="There is no account with this name",
                    hint="We cant find an account with that name (Should never happen)"
                )
            )

        # If the account is locked or not yet validated, abort the process.
        if not self._user_module.is_active(user_skel):
            raise errors.NotFound(
                i18n.translate(
                    key="viur.core.modules.user.passwordrecovery.accountlocked",
                    defaultText="This account is currently locked. You cannot change its password.",
                    hint="Attempted password recovery on a locked account"
                )
            )

        # Update the password, save the user, reset his session and show the success-template
        user_skel["password"] = skel["password"]
        user_skel.write(update_relations=False)
        self._user_module.revoke_account_access(user_skel)

        return self._user_module.render.render(
            "pwrecover_success",
            next_url=self.start_url,
            tpl=self.passwordRecoverySuccessTemplate
        )

    @tasks.CallDeferred
    def sendUserPasswordRecoveryCode(self, user_name: str, recovery_key: str, user_agent: str) -> None:
        """
            Sends the given recovery code to the user given in userName. This function runs deferred
            so there's no timing sidechannel that leaks if this user exists. Per default, we'll send the
            code by email (assuming we have working email delivery), but this can be overridden to send it
            by SMS or other means. We'll also update the changedate for this user, so no more than one code
            can be send to any given user in four hours.
        """
        if user_skel := self._user_module.viewSkel().all().filter("name.idx =", user_name).getSkel():
            user_agent = user_agents.parse(user_agent)
            email.send_email(
                tpl=self.passwordRecoveryMail,
                skel=user_skel,
                dests=[user_name],
                recovery_key=recovery_key,
                user_agent={
                    "device": user_agent.get_device(),
                    "os": user_agent.get_os(),
                    "browser": user_agent.get_browser()
                }
            )

    @exposed
    @skey(forward_payload="data", session_bound=False)
    def verify(self, data):
        def transact(key):
            skel = self._user_module.editSkel()
            if not key or not skel.read(key):
                return None

            skel["status"] = Status.WAITING_FOR_ADMIN_VERIFICATION \
                if self.registrationAdminVerificationRequired else Status.ACTIVE

            skel.write(update_relations=False)
            return skel

        if not isinstance(data, dict) or not (skel := db.run_in_transaction(transact, data.get("user_key"))):
            return self._user_module.render.view(None, tpl=self.verifyFailedTemplate)

        return self._user_module.render.view(skel, tpl=self.verifySuccessTemplate)

    def canAdd(self) -> bool:
        return self.registrationEnabled

    def addSkel(self) -> skeleton.SkeletonInstance["UserSkel"]:
        """
            Prepare the add-Skel for rendering.
            Currently only calls self._user_module.addSkel() and sets skel["status"] depending on
            self.registrationEmailVerificationRequired and self.registrationAdminVerificationRequired
            :return: viur.core.skeleton.Skeleton
        """
        skel = self._user_module.addSkel()

        if self.registrationEmailVerificationRequired:
            defaultStatusValue = Status.WAITING_FOR_EMAIL_VERIFICATION
        elif self.registrationAdminVerificationRequired:
            defaultStatusValue = Status.WAITING_FOR_ADMIN_VERIFICATION
        else:  # No further verification required
            defaultStatusValue = Status.ACTIVE

        skel.status.readOnly = True
        skel["status"] = defaultStatusValue

        if "password" in skel:
            skel.password.required = True  # The user will have to set a password

        return skel

    @force_ssl
    @exposed
    @skey(allow_empty=True)
    def add(self, *, bounce: bool = False, **kwargs):
        """
            Allows guests to register a new account if self.registrationEnabled is set to true

            .. seealso:: :func:`addSkel`, :func:`onAdded`, :func:`canAdd`, :func:`onAdd`

            :returns: The rendered, added object of the entry, eventually with error hints.

            :raises: :exc:`viur.core.errors.Unauthorized`, if the current user does not have the required permissions.
            :raises: :exc:`viur.core.errors.PreconditionFailed`, if the *skey* could not be verified.
        """
        if not self.canAdd():
            raise errors.Unauthorized()

        skel = self.addSkel()

        if (
            not kwargs  # no data supplied
            or not current.request.get().isPostRequest  # bail out if not using POST-method
            or not skel.fromClient(kwargs)  # failure on reading into the bones
            or bounce  # review before adding
        ):
            # render the skeleton in the version it could as far as it could be read.
            return self._user_module.render.add(skel)

        self._user_module.onAdd(skel)
        skel.write()

        if self.registrationEmailVerificationRequired and skel["status"] == Status.WAITING_FOR_EMAIL_VERIFICATION:
            # The user will have to verify his email-address. Create a skey and send it to his address
            skey = securitykey.create(duration=datetime.timedelta(days=7), session_bound=False,
                                      user_key=db.normalize_key(skel["key"]),
                                      name=skel["name"])
            skel.skey = BaseBone(descr="Skey")
            skel["skey"] = skey
            email.send_email(dests=[skel["name"]], tpl=self.verifyEmailAddressMail, skel=skel)

        self._user_module.onAdded(skel)  # Call onAdded on our parent user module
        return self._user_module.render.addSuccess(skel)


class GoogleAccount(UserPrimaryAuthentication):
    METHOD_NAME = "X-VIUR-AUTH-Google-Account"
    NAME = "Google Account"

    @classmethod
    def patch_user_skel(cls, skel_cls):
        """
        Modifies the UserSkel to be equipped by a bones required by Google Auth
        """
        skel_cls.uid = StringBone(
            descr="Google UserID",
            required=False,
            readOnly=True,
            unique=UniqueValue(UniqueLockMethod.SameValue, False, "UID already in use"),
            params={
                "category": "Authentication",
            },
        )

        skel_cls.sync = BooleanBone(
            descr="Sync user data with OAuth-based services",
            defaultValue=True,
            params={
                "category": "Authentication",
                "tooltip":
                    "If set, user data like firstname and lastname is automatically kept"
                    "synchronous with the information stored at the OAuth service provider"
                    "(e.g. Google Login)."
            },
        )

    @exposed
    @force_ssl
    @skey(allow_empty=True)
    def login(self, token: str | None = None, *args, **kwargs):
        if not conf.user.google_client_id:
            raise errors.PreconditionFailed("Please configure conf.user.google_client_id!")

        if not token:
            request = current.request.get()
            request.response.headers["Content-Type"] = "text/html"
            if request.response.headers.get("cross-origin-opener-policy") == "same-origin":
                # We have to allow popups here
                request.response.headers["cross-origin-opener-policy"] = "same-origin-allow-popups"

            file_path = conf.instance.core_base_path.joinpath("viur/core/template/vi_user_google_login.html")
            with open(file_path) as file:
                tpl_string = file.read()

            # FIXME: Use Jinja2 for rendering?
            tpl_string = tpl_string.replace("{{ clientID }}", conf.user.google_client_id)
            extendCsp({
                "script-src": ["sha256-JpzaUIxV/gVOQhKoDLerccwqDDIVsdn1JclA6kRNkLw="],
                "style-src": ["sha256-FQpGSicYMVC5jxKGS5sIEzrRjSJmkxKPaetUc7eamqc="]
            })
            return tpl_string

        user_info = id_token.verify_oauth2_token(token, requests.Request(), conf.user.google_client_id)
        if user_info["iss"] not in {"accounts.google.com", "https://accounts.google.com"}:
            raise ValueError("Invalid issuer")

        # Token looks valid :)
        uid = user_info["sub"]
        email = user_info["email"]

        base_skel = self._user_module.baseSkel()
        update = False
        if not (user_skel := base_skel.all().filter("uid =", uid).getSkel()):
            # We'll try again - checking if there's already an user with that email
            if not (user_skel := base_skel.all().filter("name.idx =", email.lower()).getSkel()):
                # Still no luck - it's a completely new user
                if not self.registrationEnabled:
                    if (domain := user_info.get("hd")) and domain in conf.user.google_gsuite_domains:
                        logging.debug(f"Google user is from allowed {domain} - adding account")
                    else:
                        logging.debug(f"Google user is from {domain} - denying registration")
                        raise errors.Forbidden("Registration for new users is disabled")

                user_skel = base_skel
                user_skel["uid"] = uid
                user_skel["name"] = email
                update = True

        # Take user information from Google, if wanted!
        if user_skel["sync"]:
            for target, source in {
                "name": email,
                "firstname": user_info.get("given_name"),
                "lastname": user_info.get("family_name"),
            }.items():

                if user_skel[target] != source:
                    user_skel[target] = source
                    update = True

        if update:
            assert user_skel.write()

        return self.next_or_finish(user_skel)


class UserSecondFactorAuthentication(UserAuthentication, abc.ABC):
    """Abstract class for all second factors."""
    MAX_RETRY = 3
    second_factor_rate_limit = RateLimit("user.secondfactor", MAX_RETRY, 15, "user")
    """Attempts per account and 15 minutes, counted across all second factors and sessions."""
    second_factor_login_template = "user_login_secondfactor"
    """Template to enter the TOPT on login"""

    @property
    @abc.abstractmethod
    def NAME(self) -> str:
        """Name for this factor for templates."""
        ...

    @property
    @abc.abstractmethod
    def ACTION_NAME(self) -> str:
        """The action name for this factor, used as path-segment."""
        ...

    def __init__(self, moduleName, modulePath, _user_module):
        super().__init__(moduleName, modulePath, _user_module)
        self.action_url = f"{self.modulePath}/{self.ACTION_NAME}"
        self.add_url = f"{self.modulePath}/add"
        self.start_url = f"{self.modulePath}/start"

    def _use_time_step(self, user_key: db.Key, bone_name: str, step: int) -> bool:
        """
        Stores *step*, the time step of a verified one-time code, in the bone *bone_name* of the account *user_key*.

        A one-time code stays valid for its whole time window, so a code read from a screen could be used again.
        Therefore, a code is only accepted once, and not after a newer one.

        :returns: False when the account already used this or a newer time step, True otherwise.
        """

        def check(skel):
            if (skel[bone_name] or 0) >= step:
                raise AssertionError("This one-time code was already used")

        try:
            self._user_module.skel().patch({bone_name: step}, key=user_key, check=check, update_relations=False)
        except AssertionError:
            return False

        return True


class TimeBasedOTP(UserSecondFactorAuthentication):
    METHOD_NAME = "X-VIUR-2FACTOR-TimeBasedOTP"
    WINDOW_SIZE = 5
    ACTION_NAME = "otp"
    NAME = "Time-based OTP"
    second_factor_login_template = "user_login_secondfactor"

    @dataclasses.dataclass
    class OtpConfig:
        """
        This dataclass is used to provide an interface for a OTP token
        algorithm description that is passed within the TimeBasedOTP
        class for configuration.
        """
        secret: str
        timedrift: float = 0.0
        algorithm: t.Literal["sha1", "sha256"] = "sha1"
        interval: int = 60

    class OtpSkel(skeleton.RelSkel):
        """
        This is the Skeleton used to ask for the OTP token.
        """
        otptoken = NumericBone(
            descr="Token",
            required=True,
            max=999999,
            min=0,
        )

    @classmethod
    def patch_user_skel(cls, skel_cls):
        """
        Modifies the UserSkel to be equipped by a bones required by Timebased OTP
        """
        # One-Time Password Verification
        skel_cls.otp_serial = StringBone(
            descr="OTP serial",
            searchable=True,
            params={
                "category": "Second Factor Authentication",
            },
        )

        skel_cls.otp_secret = CredentialBone(
            descr="OTP secret",
            params={
                "category": "Second Factor Authentication",
            },
        )

        skel_cls.otp_timedrift = NumericBone(
            descr="OTP time drift",
            readOnly=True,
            defaultValue=0,
            precision=1,
            params={
                "category": "Second Factor Authentication",
            },
        )

        skel_cls.otp_last_step = NumericBone(
            descr="OTP last used time step",
            readOnly=True,
            visible=False,
        )

    def get_config(self, skel: skeleton.SkeletonInstance) -> OtpConfig | None:
        """
        Returns an instance of self.OtpConfig with a provided token configuration,
        or None when there is no appropriate configuration of this second factor handler available.
        """

        if otp_secret := skel.dbEntity.get("otp_secret"):
            return self.OtpConfig(secret=otp_secret, timedrift=skel.dbEntity.get("otp_timedrift") or 0)

        return None

    def can_handle(self, skel: skeleton.SkeletonInstance) -> bool:
        """
        Specified whether the second factor authentication can be handled by the given user or not.
        """
        return bool(self.get_config(skel))

    @exposed
    def start(self):
        """
        Configures OTP login for the current session.

        A special otp_user_conf has to be specified as a dict, which is stored into the session.
        """
        session = current.session.get()

        if not (user_key := session.get("possible_user_key")):
            raise errors.PreconditionFailed(
                "Second factor can only be triggered after successful primary authentication."
            )

        user_skel = self._user_module.baseSkel()
        if not user_skel.read(user_key):
            raise errors.NotFound("The previously authenticated user is gone.")

        if not (otp_user_conf := self.get_config(user_skel)):
            raise errors.PreconditionFailed("This second factor is not available for the user")

        otp_user_conf = {
            "key": str(user_key),
        } | dataclasses.asdict(otp_user_conf)

        session = current.session.get()
        session["_otp_user"] = otp_user_conf
        session.markChanged()

        return self._user_module.render.edit(
            self.OtpSkel(),
            params={
                "name": i18n.translate(
                    f"viur.core.modules.user.{self.ACTION_NAME}",
                    default_variables={"name": self.NAME},
                ),
                "action_name": self.ACTION_NAME,
                "action_url": f"{self.modulePath}/{self.ACTION_NAME}",
            },
            tpl=self.second_factor_login_template
        )

    @exposed
    @force_ssl
    @force_post(params="otptoken")
    @skey(allow_empty=True)
    def otp(self, *args, **kwargs):
        """
        Performs the second factor validation and interaction with the client.
        """
        session = current.session.get()
        if not (otp_user_conf := session.get("_otp_user")):
            raise errors.PreconditionFailed("No OTP process started in this session")

        # Read the OTP token via the skeleton, to obtain a valid value
        skel = self.OtpSkel()
        if skel.fromClient(kwargs):
            # Count the attempt before verifying it, so parallel requests cannot get around the limit
            attempt = self.second_factor_rate_limit.decrementQuota(key=otp_user_conf["key"])
            self.second_factor_rate_limit.assertQuotaIsAvailable(key=otp_user_conf["key"])

            # Verify the otptoken. If valid, this returns the current timedrift index for this hardware OTP.
            for_time = utils.utcNow()
            interval = otp_user_conf.get("interval") or 60
            res = self.verify(
                otp=skel["otptoken"],
                secret=otp_user_conf["secret"],
                algorithm=otp_user_conf.get("algorithm") or "sha1",
                interval=interval,
                timedrift=otp_user_conf.get("timedrift") or 0.0,
                for_time=for_time,
                valid_window=self.WINDOW_SIZE
            )

            # A code that was already used is refused like a wrong one
            if res is not None and not self._use_time_step(
                db.key_helper(otp_user_conf["key"], self._user_module._resolveSkelCls().kindName),
                "otp_last_step",
                int(for_time.timestamp()) // interval + res,
            ):
                res = None
        else:
            res = None

        # Check if Token is invalid. Caution: 'if not verifyIndex' gets false positive for verifyIndex === 0!
        if res is None:
            skel.errors = [ReadFromClientError(ReadFromClientErrorSeverity.Invalid, "Wrong OTP Token", ["otptoken"])]
            return self._user_module.render.edit(
                skel,
                params={
                    "name": i18n.translate(
                        f"viur.core.modules.user.auth.{self.ACTION_NAME}",
                        default_variables={"name": self.NAME},
                    ),
                    "action_name": self.ACTION_NAME,
                    "action_url": f"{self.modulePath}/{self.ACTION_NAME}",
                },
                tpl=self.second_factor_login_template
            )

        # The code was accepted: give the attempt back, so only failed attempts count
        self.second_factor_rate_limit.incrementQuota(attempt)

        # Remove otp user config from session
        user_key = db.key_helper(otp_user_conf["key"], self._user_module._resolveSkelCls().kindName)
        del session["_otp_user"]
        session.markChanged()

        # Check if the OTP device has a time drift

        timedriftchange = float(res) - otp_user_conf["timedrift"]
        if abs(timedriftchange) > 2:
            # The time-drift change accumulates to more than 2 minutes (for interval==60):
            # update clock-drift value accordingly
            self.updateTimeDrift(user_key, timedriftchange)

        # Continue with authentication
        return self._user_module.secondFactorSucceeded(self, user_key)

    @staticmethod
    def verify(
        otp: str | int,
        secret: str,
        algorithm: str = "sha1",
        interval: int = 60,
        timedrift: float = 0.0,
        for_time: datetime.datetime | None = None,
        valid_window: int = 0,
    ) -> int | None:
        """
        Verifies the OTP passed in against the current time OTP.

        This is a fork of pyotp.verify. Rather than true/false, if valid_window > 0, it returns the index for which
        the OTP value obtained by pyotp.at(for_time=time.time(), counter_offset=index) equals the current value shown
        on the hardware token generator. This can be used to store the time drift of a given token generator.

        :param otp: the OTP token to check against
        :param secret: The OTP secret
        :param algorithm: digest function to use in the HMAC (expected to be sha1 or sha256)
        :param interval: the time interval in seconds for OTP. This defaults to 60 (old OTP c200 Generators).
        :param timedrift: The known timedrift (old index) of the hardware OTP generator
        :param for_time: Time to check OTP at (defaults to now)
        :param valid_window: extends the validity to this many counter ticks before and after the current one

        :returns: The index where verification succeeded, None otherwise
        """
        # get the hashing digest
        digest = {
            "sha1": hashlib.sha1,
            "sha256": hashlib.sha256,
        }.get(algorithm)

        if not digest:
            raise errors.NotImplemented(f"{algorithm=} is not implemented")

        if for_time is None:
            for_time = datetime.datetime.now()

        # Timedrift is updated only in fractions in order to prevent problems, but we need an integer index
        timedrift = round(timedrift)
        secret = bytes.decode(base64.b32encode(bytes.fromhex(secret)))  # decode secret
        otp = str(otp).zfill(6)  # fill with zeros in front

        # logging.debug(f"TimeBasedOTP:verify: {digest=}, {interval=}, {valid_window=}")
        totp = pyotp.TOTP(secret, digest=digest, interval=interval)

        if valid_window:
            for offset in range(timedrift - valid_window, timedrift + valid_window + 1):
                token = str(totp.at(for_time, counter_offset=offset))
                # logging.debug(f"TimeBasedOTP:verify: {offset=}, {otp=}, {token=}")
                if hmac.compare_digest(otp, token):
                    return offset

            return None

        return 0 if hmac.compare_digest(otp, str(totp.at(for_time, counter_offset=timedrift))) else None

    # FIXME: VIUR4 rename
    def updateTimeDrift(self, user_key: db.Key, idx: float) -> None:
        """
            Updates the clock-drift value.

            The value is only changed in 1/10 steps, so that a late submit by an user doesn't skew
            it out of bounds. Maximum change per call is 0.3 minutes.

            :param user_key: For which user should the update occour
            :param idx: How many steps before/behind was that token
        """
        self._user_module.skel().patch(
            {
                "+otp_timedrift": min(max(0.1 * idx, -0.3), 0.3)
            },
            key=user_key,
            update_relations=False,
        )


class AuthenticatorOTP(UserSecondFactorAuthentication):
    """
    This class handles the second factor for apps like authy and so on
    """
    METHOD_NAME = "X-VIUR-2FACTOR-AuthenticatorOTP"

    # second_factor_add_template = "user_secondfactor_add"
    # """Template to configure (add) a new TOPT"""

    ACTION_NAME = "authenticator_otp"
    """Action name provided for *otp_template* on login"""

    NAME = "Authenticator App"

    # FIXME: The second factor add has to be rewritten entirely to ActionSkel paradigm.
    '''
    @exposed
    @force_ssl
    @skey(allow_empty=True)
    def add(self, otp=None):
        """
        We try to read the otp_app_secret from the current session. When this fails we generate a new one and store
        it in the session.

        If an otp and a skey are provided we are validate the skey and the otp. If both is successfully we store
        the otp_app_secret from the session in the user entry.
        """
        current_session = current.session.get()

        if not (otp_app_secret := current_session.get("_maybe_otp_app_secret")):
            otp_app_secret = AuthenticatorOTP.generate_otp_app_secret()
            current_session["_maybe_otp_app_secret"] = otp_app_secret
            current_session.markChanged()

        if otp is None:
            return self._user_module.render.second_factor_add(
                tpl=self.second_factor_add_template,
                action_name=self.ACTION_NAME,
                name=i18n.translate(
                    f"viur.core.modules.user.auth{self.ACTION_NAME}",
                    default_variables={"name": self.NAME},
                ),
                add_url=self.add_url,
                otp_uri=AuthenticatorOTP.generate_otp_app_secret_uri(otp_app_secret))
        else:
            if not AuthenticatorOTP.verify_otp(otp, otp_app_secret):
                return self._user_module.render.second_factor_add(
                    tpl=self.second_factor_add_template,
                    action_name=self.ACTION_NAME,
                    name=i18n.translate(
                        f"viur.core.modules.user.auth.{self.ACTION_NAME}",
                        default_variables={"name": self.NAME},
                    ),
                    add_url=self.add_url,
                    otp_uri=AuthenticatorOTP.generate_otp_app_secret_uri(otp_app_secret))  # to add errors

            # Now we can set the otp_app_secret to the current User and render der Success-template
            AuthenticatorOTP.set_otp_app_secret(otp_app_secret)
            return self._user_module.render.second_factor_add_success(
                action_name=self.ACTION_NAME,
                name=i18n.translate(
                    f"viur.core.modules.user.auth.{self.ACTION_NAME}",
                    default_variables={"name": self.NAME},
                ),
            )
    '''

    def can_handle(self, skel: skeleton.SkeletonInstance) -> bool:
        """
        We can only handle the second factor if we have stored an otp_app_secret before.
        """
        return bool(skel.dbEntity.get("otp_app_secret", ""))

    @classmethod
    def patch_user_skel(cls, skel_cls):
        """
        Modifies the UserSkel to be equipped by bones required by Authenticator App
        """
        # Authenticator OTP Apps (like Authy)
        skel_cls.otp_app_secret = CredentialBone(
            descr="OTP Secret (App-Key)",
            params={
                "category": "Second Factor Authentication",
            },
        )

        skel_cls.otp_app_last_step = NumericBone(
            descr="OTP App last used time step",
            readOnly=True,
            visible=False,
        )

    @classmethod
    def set_otp_app_secret(cls, otp_app_secret=None):
        """
        Write a new OTP Token in the current user entry.
        """
        if otp_app_secret is None:
            logging.error("No 'otp_app_secret' is provided")
            raise errors.PreconditionFailed("No 'otp_app_secret' is provided")
        if not (cuser := current.user.get()):
            raise errors.Unauthorized()

        def transaction(user_key):
            if not (user := db.get(user_key)):
                raise errors.NotFound()
            user["otp_app_secret"] = otp_app_secret
            db.put(user)

        db.run_in_transaction(transaction, cuser["key"])

    @classmethod
    def generate_otp_app_secret_uri(cls, otp_app_secret) -> str:
        """
        :return an otp uri like otpauth://totp/Example:alice@google.com?secret=ABCDEFGH1234&issuer=Example
        """
        if not (cuser := current.user.get()):
            raise errors.Unauthorized()
        if not (issuer := conf.user.otp_issuer):
            logging.warning(
                f"conf.user.otp_issuer is None we replace the issuer by {conf.instance.project_id=}")
            issuer = conf.instance.project_id

        return pyotp.TOTP(otp_app_secret).provisioning_uri(name=cuser["name"], issuer_name=issuer)

    @classmethod
    def generate_otp_app_secret(cls) -> str:
        """
        Generate a new OTP Secret
        :return an otp
        """
        return pyotp.random_base32()

    @classmethod
    def verify_otp(cls, otp: str | int, secret: str, for_time: datetime.datetime | None = None) -> bool:
        return pyotp.TOTP(secret).verify(otp, for_time=for_time)

    @exposed
    def start(self):
        otp_user_conf = {"attempts": 0}
        session = current.session.get()
        session["_otp_user"] = otp_user_conf
        session.markChanged()
        return self._user_module.render.edit(
            TimeBasedOTP.OtpSkel(),
            params={
                "name": i18n.translate(
                    f"viur.core.modules.user.auth.{self.ACTION_NAME}",
                    default_variables={"name": self.NAME},
                ),
                "action_name": self.ACTION_NAME,
                "action_url": self.action_url,
            },
            tpl=self.second_factor_login_template,
        )

    @exposed
    @force_ssl
    @force_post(params="otptoken")
    @skey
    def authenticator_otp(self, **kwargs):
        """
        We verify the otp here with the secret we stored before.
        """
        session = current.session.get()
        user_key = db.Key(self._user_module.kindName, session["possible_user_key"])

        if not session.get("_otp_user"):
            raise errors.PreconditionFailed("No OTP process started in this session")

        if not (user := db.get(user_key)):
            raise errors.NotFound()

        skel = TimeBasedOTP.OtpSkel()
        if not skel.fromClient(kwargs):
            raise errors.PreconditionFailed()
        otp_token = str(skel["otptoken"]).zfill(6)

        # Count the attempt before verifying it, so parallel requests cannot get around the limit
        attempt = self.second_factor_rate_limit.decrementQuota(key=user_key.id_or_name)
        self.second_factor_rate_limit.assertQuotaIsAvailable(key=user_key.id_or_name)

        for_time = utils.utcNow()
        if (
            AuthenticatorOTP.verify_otp(otp=otp_token, secret=user["otp_app_secret"], for_time=for_time)
            # A code that was already used is refused like a wrong one
            and self._use_time_step(
                user_key, "otp_app_last_step", pyotp.TOTP(user["otp_app_secret"]).timecode(for_time)
            )
        ):
            # The code was accepted: give the attempt back, so only failed attempts count
            self.second_factor_rate_limit.incrementQuota(attempt)
            return self._user_module.secondFactorSucceeded(self, user_key)

        skel.errors = [ReadFromClientError(ReadFromClientErrorSeverity.Invalid, "Wrong OTP Token", ["otptoken"])]
        return self._user_module.render.edit(
            skel,
            params={
                "name": i18n.translate(
                    f"viur.core.modules.user.auth.{self.ACTION_NAME}",
                    default_variables={"name": self.NAME},
                ),
                "action_name": self.ACTION_NAME,
                "action_url": self.action_url,
            },
            tpl=self.second_factor_login_template,
        )


_HOSTNAME_RE = re.compile(r"[a-z0-9.-]+")


def _is_redirect_allowed(url: str, whitelist: t.Iterable[str]) -> bool:
    """
    Checks whether *url* matches one of the redirect patterns in *whitelist*.

    Scheme, host, port and path are matched separately (via :func:`fnmatch.fnmatchcase`),
    so a wildcard in a pattern can never reach beyond its component, e.g. from the host
    into the path, the query or a user-info part of *url*. Query and fragment of *url*
    are not considered.

    URLs with user info (``user@host``), backslashes, a scheme other than http/https or
    a hostname containing anything but letters, digits, dots and dashes are rejected,
    because browsers may resolve them to a different host than :func:`urllib.parse.urlsplit`.
    This also rejects IPv6 literals.

    A pattern without a port only matches URLs without an explicit port;
    a pattern without a path matches any path. The pattern ``*`` allows any URL.
    """
    if "\\" in url:
        return False

    try:
        target = urllib.parse.urlsplit(url)
        target_port = target.port
    except ValueError:
        return False

    if (
        target.scheme not in ("http", "https")
        or "@" in target.netloc
        or not target.hostname
        or not _HOSTNAME_RE.fullmatch(target.hostname)
    ):
        return False

    for pattern in whitelist:
        if pattern == "*":
            return True

        scheme, sep, rest = pattern.partition("://")
        if not sep:
            continue

        netloc, slash, path = rest.partition("/")
        host, has_port, port = netloc.partition(":")

        if not fnmatch.fnmatchcase(target.scheme, scheme.lower()):
            continue

        if not fnmatch.fnmatchcase(target.hostname, host.lower()):
            continue

        if has_port:
            if target_port is None or not fnmatch.fnmatchcase(str(target_port), port):
                continue
        elif target_port is not None:
            continue

        if slash and not fnmatch.fnmatchcase(target.path or "/", f"/{path}"):
            continue

        return True

    return False


def _has_app_login_access() -> bool:
    """
    Checks the current user against :attr:`conf.user.app_login_access`.

    ``None`` grants access to every authenticated user. Otherwise the format of
    :func:`viur.core.decorators.access` applies: any entry grants access, and a list, tuple or
    set as entry requires all of its rights.
    """
    if (required := conf.user.app_login_access) is None:
        return True

    user_access = current.user.get()["access"]
    return any(
        all(right in user_access for right in utils.ensure_iterable(entry))
        for entry in utils.ensure_iterable(required)
    )


class User(List):
    """
    The User module is used to manage and authenticate users in a ViUR system.

    It is used in almost any ViUR project, but ViUR can also function without any user capabilites.
    """

    kindName = "user"
    addTemplate = "user_add"
    addSuccessTemplate = "user_add_success"

    authenticationProviders: t.Iterable[UserPrimaryAuthentication] = tuple(filter(
        None, (
            UserPassword,
            conf.user.google_client_id and GoogleAccount,
        )
    ))
    """
    Specifies primary authentication providers that are made available
    as sub-modules under `user/auth_<classname>`. They might require
    customization or configuration.
    """

    secondFactorProviders: t.Iterable[UserSecondFactorAuthentication] = (
        TimeBasedOTP,
        AuthenticatorOTP,
    )
    """
    Specifies secondary authentication providers that are made available
    as sub-modules under `user/f2_<classname>`. They might require
    customization or configuration, which is determined during the
    login-process depending on the user that wants to login.
    """

    validAuthenticationMethods = tuple(filter(
        None, (
            (UserPassword, AuthenticatorOTP),
            (UserPassword, TimeBasedOTP),
            (UserPassword, None),
            (GoogleAccount, None) if conf.user.google_client_id else None,
        )
    ))
    """
    Specifies the possible combinations of primary- and secondary factor
    login methos.

    GoogleLogin defaults to no second factor, as the Google Account can be
    secured by a secondary factor. AuthenticatorOTP and TimeBasedOTP are only
    handled when there is a user-dependent configuration available.
    """

    msg_missing_second_factor = "Second factor required but not configured for this user."

    secondFactorTimeWindow = datetime.timedelta(minutes=10)

    default_order = "name.idx"

    roles = {
        "admin": "*",
    }

    credential_bones: tuple[str, ...] = ("password", "otp_secret", "otp_app_secret")
    """
    Bones holding the credentials of an account. Only "root" may set them for another account.
    Computed bones (``compute``) are written on every save without a change check, so they are not protected
    and don't qualify as credential bones.
    """

    def __init__(self, moduleName, modulePath):
        for provider in self.authenticationProviders:
            assert issubclass(provider, UserPrimaryAuthentication)
            name = f"auth_{provider.__name__.lower()}"
            setattr(self, name, provider(name, f"{modulePath}/{name}", self))

        for provider in self.secondFactorProviders:
            assert issubclass(provider, UserSecondFactorAuthentication)
            name = f"f2_{provider.__name__.lower()}"
            setattr(self, name, provider(name, f"{modulePath}/{name}", self))

        super().__init__(moduleName, modulePath)

    def adminInfo(self):
        ret = {
            "icon": "person-fill",
        }

        if self.is_admin(current.user.get()):
            ret |= {
                "actions": [
                    "trigger_kick",
                    "trigger_takeover",
                ],
                "customActions": {
                    "trigger_kick": {
                        "name": i18n.translate(
                            key="viur.core.modules.user.customActions.kick",
                            defaultText="Kick user",
                            hint="Title of the kick user function"
                        ),
                        "icon": "trash2-fill",
                        "action": "fetch",
                        "url": "/vi/{{module}}/trigger/kick/{{key}}?skey={{skey}}",
                        "confirm": i18n.translate(
                            key="viur.core.modules.user.customActions.kick.confirm",
                            defaultText="Do you really want to drop all sessions of the selected user from the system?",
                        ),
                        "success": i18n.translate(
                            key="viur.core.modules.user.customActions.kick.success",
                            defaultText="Sessions of the user are being invalidated.",
                        ),
                    },
                    "trigger_takeover": {
                        "name": i18n.translate(
                            key="viur.core.modules.user.customActions.takeover",
                            defaultText="Take-over user",
                            hint="Title of the take user over function"
                        ),
                        "icon": "file-person-fill",
                        "action": "fetch",
                        "url": "/vi/{{module}}/trigger/takeover/{{key}}?skey={{skey}}",
                        "confirm": i18n.translate(
                            key="viur.core.modules.user.customActions.takeover.confirm",
                            defaultText="Do you really want to replace your current user session by a "
                                        "user session of the selected user?",
                        ),
                        "success": i18n.translate(
                            key="viur.core.modules.user.customActions.takeover.success",
                            defaultText="You're now know as the selected user!",
                        ),
                        "then": "reload-vi",
                    },
                },
            }

        return ret

    def get_role_defaults(self, role: str) -> set[str]:
        """
        Returns a set of default access rights for a given role.

        Defaults to "admin" usage for any role > "user"
        and "scriptor" usage for "admin" role.
        """
        ret = set()

        if role in ("viewer", "editor", "admin"):
            ret.add("admin")

        if role == "admin":
            ret.add("scriptor")

        return ret

    def addSkel(self) -> skeleton.SkeletonInstance["UserSkel"]:
        skel = super().addSkel().clone()

        if self.is_admin(current.user.get()):
            # An admin tries to add a new user.
            skel.status.readOnly = False
            skel.status.visible = True
            skel.access.readOnly = False
            skel.access.visible = True

        else:
            skel.status.readOnly = True
            skel["status"] = Status.UNSET
            skel.status.visible = False
            skel.access.readOnly = True
            skel["access"] = []
            skel.access.visible = False

        if not self.is_admin(current.user.get()):
            # Roles grant access rights, so only admins may set them; root access only root (see UserSkel.write).
            skel.roles.readOnly = True

        if "password" in skel:
            # Unlock and require a password
            skel.password.required = True
            skel.password.visible = True
            skel.password.readOnly = False

        skel.name.readOnly = False  # Don't enforce readonly name in user/add
        return skel

    def editSkel(self, *args, **kwargs) -> skeleton.SkeletonInstance["UserSkel"]:
        skel = super().editSkel().clone()

        if "password" in skel:
            skel.password.required = False
            skel.password.visible = True
            skel.password.readOnly = False

        cuser = current.user.get()
        lock = not self.is_admin(cuser)
        skel.name.readOnly = lock
        skel.status.readOnly = lock
        # Roles grant access rights, so only admins may set them; root access only root (see UserSkel.write).
        skel.access.readOnly = skel.roles.readOnly = lock

        return skel

    def secondFactorProviderByClass(self, cls) -> UserSecondFactorAuthentication:
        return getattr(self, f"f2_{cls.__name__.lower()}")

    def getCurrentUser(self):
        session = current.session.get()

        req = current.request.get()
        if session and (session.loaded or req.is_deferred) and (user := session.get("user")):
            skel = self.baseSkel()
            skel.setEntity(user)
            return skel

        return None

    def continueAuthenticationFlow(self, provider: UserPrimaryAuthentication, user_key: db.Key):
        """
        Continue authentication flow when primary authentication succeeded.
        """
        skel = self.baseSkel()

        if not skel.read(user_key):
            raise errors.NotFound("User was not found.")

        if not provider.can_handle(skel):
            raise errors.Forbidden("User is not allowed to use this primary login method.")

        session = current.session.get()
        session["possible_user_key"] = user_key.id_or_name
        session["_primary_provider"] = provider.moduleName  # for finish_authentication after the second factor
        session["_secondFactorStart"] = utils.utcNow()
        session.markChanged()

        second_factor_providers = []

        for auth_provider, second_factor in self.validAuthenticationMethods:
            if isinstance(provider, auth_provider):
                if second_factor is not None:
                    second_factor_provider_instance = self.secondFactorProviderByClass(second_factor)
                    if second_factor_provider_instance.can_handle(skel):
                        second_factor_providers.append(second_factor_provider_instance)
                else:
                    second_factor_providers.append(None)

        if len(second_factor_providers) > 1 and None in second_factor_providers:
            # We have a second factor. So we can get rid of the None
            second_factor_providers.pop(second_factor_providers.index(None))

        if len(second_factor_providers) == 0:
            raise errors.NotAcceptable(self.msg_missing_second_factor)
        elif len(second_factor_providers) == 1:
            if second_factor_providers[0] is None:
                # We allow sign-in without a second factor
                return provider.finish_authentication(skel)
            # We have only one second factor we don't need the choice template
            return second_factor_providers[0].start(user_key)

        # In case there is more than one second factor provider remaining, let the user decide!
        current.session.get()["_secondfactor_providers"] = {
            second_factor.start_url: second_factor.NAME
            for second_factor in second_factor_providers
            if second_factor.VISIBLE
        }

        return self.select_secondfactor_provider()

    def secondFactorSucceeded(self, provider: UserSecondFactorAuthentication, user_key: db.Key):
        """
        Continue authentication flow when secondary authentication succeeded.
        """
        session = current.session.get()
        if session["possible_user_key"] != user_key.id_or_name:
            raise errors.Forbidden()

        # Assert that the second factor verification finished in time
        if utils.utcNow() - session["_secondFactorStart"] > self.secondFactorTimeWindow:
            raise errors.RequestTimeout()

        # Continue with the primary authentication of this login
        if not (primary_name := session.get("_primary_provider")):
            raise errors.PreconditionFailed("The login has to be started again.")

        skel = self.skel()
        if not skel.read(user_key):
            raise errors.NotFound("User was not found.")

        return getattr(self, primary_name).finish_authentication(skel)

    def is_active(self, skel: skeleton.SkeletonInstance) -> bool | None:
        """
        Hookable check if a user is defined as "active" and can login.

        :param skel: The UserSkel of the user who wants to login.
        :returns: Returns True or False when the result is unambigous and the user is active or not. \
            Returns None when the provided skel doesn't provide enough information for determination.
        """
        if skel and "status" in skel:
            status = skel["status"]
            if not isinstance(status, (Status, int)):
                try:
                    status = int(status)
                except ValueError:
                    status = Status.UNSET

            return status >= Status.ACTIVE

        return None

    def is_root(self, skel: skeleton.SkeletonInstance) -> bool | None:
        """
        Hookable check if a user is defined as "root".

        This is the rank boundary of the user module: only root may manage root accounts (see :meth:`can_manage`) and
        grant root access (see ``UserSkel.write``). Overriding it moves this boundary.

        :param skel: The UserSkel of the user who should be checked for root privileges.
        :returns: Returns True or False when the result is unambigous and the user is root or not. \
            Returns None when the provided skel doesn't provide enough information for determination.
        """
        if skel and "access" in skel:
            return "root" in (skel["access"] or ())

        return None

    def is_admin(self, skel: skeleton.SkeletonInstance) -> bool | None:
        """
        Hookable check if a user is defined as "admin" and can edit or log into other users.
        Defaults to "root" users only.

        :param skel: The UserSkel of the user who wants should be checked for user admin privileges.
        :returns: Returns True or False when the result is unambigous and the user is admin or not. \
            Returns None when the provided skel doesn't provide enough information for determination.
        """
        return self.is_root(skel)

    def authenticateUser(self, key: db.Key, **kwargs):
        """
            Performs Log-In for the current session and the given user key.

            This resets the current session: All fields not explicitly marked as persistent
            by conf.user.session_persistent_fields_on_login are gone afterwards.

            :param key: The (DB-)Key of the user we shall authenticate
        """
        skel = self.baseSkel()
        if not skel.read(key):
            raise ValueError(f"Unable to authenticate unknown user {key}")

        # Verify that this user account is active
        if not self.is_active(skel):
            raise errors.Forbidden("The user is disabled and cannot be authenticated.")

        # Update session for user
        session = current.session.get()
        # Remember persistent fields...
        take_over = {k: v for k, v in session.items() if k in conf.user.session_persistent_fields_on_login}
        session.reset()
        # and copy them over to the new session
        session |= take_over

        # Update session, user and request
        session["user"] = skel.dbEntity

        current.request.get().response.headers[securitykey.SECURITYKEY_STATIC_HEADER] = session.static_security_key
        current.user.set(self.getCurrentUser())

        self.onLogin(skel)

        return self.render.render("login_success", skel, **kwargs)


    # Action for primary authentication selection

    def SelectAuthenticationProviderSkel(self):
        providers = {}
        first = None
        for provider in self.authenticationProviders:
            if not provider.VISIBLE:
                continue

            provider = getattr(self, f"auth_{provider.__name__.lower()}")
            providers[provider.start_url] = provider.NAME

            if first is None:
                first = provider.start_url

        class SelectAuthenticationProviderSkel(skeleton.RelSkel):
            provider = SelectBone(
                descr="Authentication method",
                required=True,
                values=providers,
                defaultValue=first,
            )

        return SelectAuthenticationProviderSkel()

    @exposed
    def select_authentication_provider(self, **kwargs):
        skel = self.SelectAuthenticationProviderSkel()

        # Read required bones from client
        if len(skel.provider.values) > 1 and (not kwargs or not skel.fromClient(kwargs)):
            return self.render.render("select_authentication_provider", skel)

        return self.render.render("select_authentication_provider_success", skel, next_url=skel["provider"])

    # Action for second factor select

    class SelectSecondFactorProviderSkel(skeleton.RelSkel):
        provider = SelectBone(
            descr="Second factor",
            required=True,
            values=lambda: current.session.get()["_secondfactor_providers"] or (),
        )

    @exposed
    def select_secondfactor_provider(self, **kwargs):
        skel = self.SelectSecondFactorProviderSkel()

        # Read required bones from client
        if not kwargs or not skel.fromClient(kwargs):
            return self.render.render("select_secondfactor_provider", skel)

        del current.session.get()["_secondfactor_providers"]

        return self.render.render("select_secondfactor_provider_success", skel, next_url=skel["provider"])

    @exposed
    @skey
    def logout(self, **kwargs):
        """
            Implements the logout action. It also terminates the current session (all keys not listed
            in viur.session_persistent_fields_on_logout will be lost).
        """
        if not (user := current.user.get()):
            raise errors.Unauthorized()

        self.onLogout(user)

        session = current.session.get()

        if take_over := {k: v for k, v in session.items() if k in conf.user.session_persistent_fields_on_logout}:
            session.reset()
            session |= take_over
        else:
            session.clear()

        current.user.set(None)  # set user to none in context var

        return self.render.render("logout_success")

    @exposed
    def login(self, *args, **kwargs):
        return self.select_authentication_provider()

    def onLogin(self, skel: skeleton.SkeletonInstance):
        """
        Hook to be called on user login.
        """
        # Update the lastlogin timestamp (if available!)
        if "lastlogin" in skel:
            now = utils.utcNow()

            # Conserve DB-Writes: Update the user max once in 30 Minutes (why??)
            if not skel["lastlogin"] or ((now - skel["lastlogin"]) > datetime.timedelta(minutes=30)):
                skel["lastlogin"] = now
                skel.write(update_relations=False)

        logging.info(f"""User {skel["name"]} logged in""")

    def onLogout(self, skel: skeleton.SkeletonInstance):
        """
        Hook to be called on user logout.
        """
        logging.info(f"""User {skel["name"]} logged out""")

    @exposed
    def view(self, key: db.KeyType = "self", *args, **kwargs):
        """
            Allow a special key "self" to reference the current user.

            By default, any authenticated user can view its own user entry,
            to obtain access rights and any specific user information.
            This behavior is defined in the customized `canView` function,
            which is overwritten by the User-module.

            The rendered skeleton can be modified or restriced by specifying
            a customized view-skeleton.
        """
        if key == "self":
            if user := current.user.get():
                key = user["key"]
            else:
                raise errors.Unauthorized("Cannot view 'self' with unknown user")

        return super().view(key, *args, **kwargs)

    def canView(self, skel) -> bool:
        if user := current.user.get():
            if skel["key"] == user["key"]:
                return True

            if self.is_admin(user) or "user-view" in user["access"]:
                return True

        return False

    @exposed
    @skey(allow_empty=True)
    def edit(self, key: db.KeyType = "self", *args, **kwargs):
        """
            Allow a special key "self" to reference the current user.

            This modification will only allow to use "self" as a key;
            The specific access right to let the user edit itself must
            still be customized.

            The rendered and editable skeleton can be modified or restriced
            by specifying a customized edit-skeleton.
        """
        if key == "self":
            if user := current.user.get():
                key = user["key"]
            else:
                raise errors.Unauthorized("Cannot edit 'self' with unknown user")

        return super().edit(key, *args, **kwargs)

    @exposed
    def getAuthMethods(self, *args, **kwargs):
        """Legacy method prior < viur-core 3.8: Inform tools like Admin which authentication to use"""
        logging.warning("DEPRECATED!!! Use '/user/login'-method for this, or update your admin version!")

        res = [
            (primary.METHOD_NAME, secondary.METHOD_NAME if secondary else None)
            for primary, secondary in self.validAuthenticationMethods
        ]

        return json.dumps(res)

    @exposed
    @force_post
    @skey
    def trigger(self, action: str, key: str):
        # Check for provided access right definition (equivalent to client-side check), fallback to root!
        access = self.adminInfo().get("customActions", {}).get(f"trigger_{action}", {}).get("access") or ()
        if not (
            (cuser := current.user.get())
            and (
                any(role in cuser["access"] for role in access)
                or self.is_admin(cuser)
            )
        ):
            raise errors.Unauthorized()

        skel = self.skel()
        if not skel.read(key) and not (skel := skel.all().mergeExternalFilter({"name": key}).getSkel()):
            raise errors.NotFound("The provided user does not exist.")

        if not self.can_manage(skel):
            raise errors.Unauthorized()

        match action:
            case "takeover":
                self.authenticateUser(skel["key"])

            case "kick":
                session.kick_user(skel["key"])

            case _:
                raise errors.NotImplemented(f"Action {action!r} not implemented")

        return self.render.render(f"trigger/{action}Success", skel)

    @exposed
    @access(_has_app_login_access, offer_login=True)
    def get_cookie_for_app(self, redirect_to: str = None):
        """
        Generates a session cookie for the currently logged-in user and hands it to an external
        client (script, native app, or WebView).

        This endpoint is the entry point of a *App Login Flow*.  A logged-in user
        authenticates normally in the browser and then opens this URL. Which users may do so
        is configured by :attr:`conf.user.app_login_access` (default: every authenticated user).
        The backend creates a fresh ViUR session (see :meth:`_get_cookie_for_app`) and
        delivers the resulting ``Set-Cookie`` string to the caller.

        **Typical usage — local Python client / script:**

        The caller spins up a temporary local HTTP server (e.g. on ``http://localhost:60000``)
        and passes its address as *redirect_to*::

            /vi/user/get_cookie_for_app?redirect_to=http://localhost:60000

        After the user authenticates in the browser, the backend redirects to::

            http://localhost:60000?cookie=<url-encoded Set-Cookie string>&app=<project_id>

        The local server can then extract only the ``name=value`` part of the cookie string
        (everything before the first ``;``) and use it for subsequent API calls::

            cookie_str = qs["cookie"][0]              # full Set-Cookie value
            key, value = cookie_str.split(";", 1)[0].split("=")
            session.cookies.update({key: value})

        The ``app`` query parameter is set by the server to ``conf.instance.project_id`` and
        lets the client distinguish between multiple backends / cache credentials per project.

        **Alternative — WebView / browser redirect:**

        When the receiving side is a browser or WebView the full ``Set-Cookie`` string can be
        forwarded to :meth:`apply_login_cookie` to let the framework activate the session.

        Without *redirect_to*, requests with ``Sec-Fetch-Site: same-site`` or ``cross-site`` are refused with
        ``403 Forbidden``, so another site cannot fetch the cookie. With *redirect_to*, the whitelist decides.

        :param redirect_to: Optional callback URL.  When provided the caller is redirected to
            that URL with two query parameters appended automatically:

            - ``cookie`` – URL-encoded ``Set-Cookie`` string (``name=value;flags…``).
            - ``app`` – the server's GCP project ID (``conf.instance.project_id``).

            They are added to the query of the URL, in front of a fragment.
            When omitted, the raw ``Set-Cookie`` string is returned as ``text/plain``
            (useful for debugging or direct API calls).

        .. warning:: **Open-redirect / session-hijacking risk**

            Because the session cookie is appended as a plain query parameter, an
            attacker who can convince an authenticated user to click a crafted link
            (e.g. via phishing) could redirect the browser to an evil server that
            simply harvests the ``cookie`` parameter and gains full session access.

            To mitigate this, all ``redirect_to`` values are validated against
            :attr:`conf.user.redirect_whitelist`. Scheme, host, port and path are matched
            separately, so a wildcard cannot reach from the host into the path or query.
            Only explicitly whitelisted URL patterns are accepted;
            anything else is rejected with ``403 Forbidden``.
            Configure the whitelist in your project to include every legitimate
            callback origin (local scripts, internal tooling, etc.).

        :raises errors.Forbidden: When *redirect_to* does not match any entry in
            :attr:`conf.user.redirect_whitelist`, or when ``Sec-Fetch-Site`` does not allow the request.
        :raises errors.Redirect: Always raised when *redirect_to* is supplied and allowed.
        """
        # Without redirect_to the cookie is returned in the response, which another site must not fetch. With
        # redirect_to the whitelist decides: a link from another version of the app is "cross-site" (appspot.com is
        # a public suffix) or "same-site" (custom domain), but has to work.
        fetch_site = current.request.get().request.headers.get("Sec-Fetch-Site")
        if not redirect_to and fetch_site not in (None, "none", "same-origin"):
            raise errors.Forbidden("The App Login Flow cannot be started from this origin")

        if redirect_to:
            whitelist = utils.ensure_iterable(conf.user.redirect_whitelist)
            if not _is_redirect_allowed(redirect_to, whitelist):
                raise errors.Forbidden(f"Redirect target is not whitelisted")
            url = urllib.parse.urlsplit(redirect_to)
            query = urllib.parse.urlencode({"cookie": self._get_cookie_for_app(), "app": conf.instance.project_id})
            raise errors.Redirect(url._replace(query=f"{url.query}&{query}" if url.query else query).geturl())
        current.request.get().response.headers["Content-Type"] = "text/plain"
        return self._get_cookie_for_app()

    def _get_cookie_for_app(self) -> str:
        """
        Creates a new, standalone ViUR session for the current user and returns the
        corresponding ``Set-Cookie`` header value.

        Unlike the regular session created during a normal login, this session is intentionally
        **not** attached to the current HTTP request.  Instead it is persisted directly in
        Datastore so that a different HTTP client can pick it up via :meth:`apply_login_cookie`.

        The created session entity mirrors the structure of a regular :class:`Session` entry:

        - ``data["user"]``          – the full user ``dbEntity`` (needed by the session loader).
        - ``data["is_app_session"]``– flag to distinguish app sessions from regular browser sessions.
        - ``static_security_key``   – random value, same role as in normal sessions.
        - ``lastseen``              – current timestamp so the session is not immediately garbage-
          collected.
        - ``user``                  – stringified user key for server-side user-based queries.

        :returns: A ``Set-Cookie`` header value in the form
            ``<cookie_name>=<key>;<flags>`` where ``<flags>`` is produced by
            :meth:`Session.build_flags` (``Path=/; HttpOnly; SameSite=…; Secure; Max-Age=…``).
        """
        cookie_key = utils.string.random(42)
        db_session = db.Entity(db.Key(Session.kindName, cookie_key))
        data = db.Entity()
        data["user"] = current.user.get().dbEntity
        data["is_app_session"] = True
        db_session["data"] = db.fix_unindexable_properties(data)
        db_session["static_security_key"] = utils.string.random(42)
        db_session["lastseen"] = time.time()
        db_session["user"] = str(current.user.get()["key"])
        db_session.exclude_from_indexes = {"data"}
        db.put(db_session)

        # Provide Set-Cookie header entry with configured properties
        return f"{Session.cookie_name}={cookie_key};{Session.build_flags()}"

    @exposed
    def apply_login_cookie(self, cookie: str = None, skey: str = None):
        """
        Redirect endpoint to load session from the given cookie.

        This is the second half of the *App Login Flow*.  A native app or WebView that received a
        ``Set-Cookie`` string from :meth:`get_cookie_for_app` (typically via a redirect URL
        parameter) calls this endpoint to activate the embedded session for its own HTTP context.

        The session is only switched with a security key of the caller's current session, so a foreign site
        cannot switch a browser into another account. Without *skey*, the given cookie is ignored: a security key
        is created in the current session, and the flow is started again with it at
        :attr:`conf.user.app_login_origin`, so the cookie comes from the browser's own login there.
        A caller that appends a security key of its own session to ``redirect_to`` skips this round trip.

        The flow is:

        1. Parse the raw ``Set-Cookie`` string with :class:`http.cookies.SimpleCookie`.
        2. Look for the expected session cookie name (:attr:`Session.cookie_name`).
        3. Reset the caller's current (anonymous) session.
        4. Inject the cookie value into the current request's cookie jar so that
           :meth:`Session.load` can find the pre-built Datastore session.
        5. Redirect to ``/`` – from this point on the caller is fully authenticated.

        :param cookie: A raw ``Set-Cookie`` header value as produced by :meth:`_get_cookie_for_app`,
            e.g. ``viur_cookie_myproject=<key>;Path=/;HttpOnly;…``.
        :param skey: A security key of the caller's current session.
        :raises errors.Redirect: On success to ``/``; without *skey* to :meth:`get_cookie_for_app`.
        :raises errors.PreconditionFailed: When *skey* is invalid.
        :raises errors.BadRequest: When the cookie string does not contain a recognisable session
            cookie (i.e. :attr:`Session.cookie_name` is absent after parsing).
        """
        if not skey:
            # Start the flow again with a security key of this session. The origin comes from the configuration,
            # never from the request, as it receives this security key.
            query = urllib.parse.urlencode({"skey": securitykey.create()})
            redirect_to = f"{current.request.get().request.host_url}{self.modulePath}/apply_login_cookie?{query}"
            origin = conf.user.app_login_origin or f"https://{conf.instance.project_id}.appspot.com"
            query = urllib.parse.urlencode({"redirect_to": redirect_to})
            raise errors.Redirect(f"{origin}{self.modulePath}/get_cookie_for_app?{query}")

        # An invalid key is refused instead of starting again, which would loop without a session cookie
        if not securitykey.validate(skey):
            raise errors.PreconditionFailed()

        cookies = SimpleCookie()
        cookies.load(cookie or "")
        if Session.cookie_name in cookies:
            session_cookie = cookies[Session.cookie_name]
            current.session.get().reset()
            current.request.get().request.cookies[session_cookie.key] = session_cookie.value
            current.session.get().load()
            raise errors.Redirect("/")
        else:
            raise errors.BadRequest

    def can_manage(self, skel: skeleton.SkeletonInstance) -> bool:
        """
        Checks if the current user may edit, delete, clone, take over or kick the account *skel*.

        Root accounts can only be managed by root users, regardless of :meth:`is_admin`, which a project may extend
        for the management of other users. Projects may override this to add ranks of their own.

        Known limit: the account is checked as read before the change, outside the transactions that write or
        delete it, so a concurrent promotion to root is not covered.

        :param skel: The UserSkel of the account that is about to be managed.
        """
        # Move the check into the write/delete transactions once Skeleton.write / Skeleton.delete offer a hook there.
        return not self.is_root(skel) or bool(self.is_root(current.user.get()))

    def canEdit(self, skel: skeleton.SkeletonInstance) -> bool:
        if not self.can_manage(skel) or not super().canEdit(skel):
            return False

        # Only admins may set the credentials of other accounts. Locked here, as editSkel is built before the account
        # to be edited is known. The credentials of a clone stay open, as it creates a new account; this is told by
        # the operation, not by the skeleton.
        cuser = current.user.get()
        if (
            not self.is_admin(cuser)
            and not (cuser and skel["key"] == cuser["key"])
            and not _is_cloning.get()
        ):
            for name in self.credential_bones:
                if name in skel:
                    getattr(skel, name).readOnly = True

        return True

    @exposed
    @force_ssl
    @skey(allow_empty=True)
    def clone(self, *args, **kwargs):
        token = _is_cloning.set(True)
        try:
            return super().clone(*args, **kwargs)
        finally:
            _is_cloning.reset(token)

    def canDelete(self, skel: skeleton.SkeletonInstance) -> bool:
        return self.can_manage(skel) and super().canDelete(skel)

    def onClone(self, skel: skeleton.SkeletonInstance, src_skel: skeleton.SkeletonInstance):
        super().onClone(skel, src_skel=src_skel)

        # Reading the source discarded the presets of addSkel, so the bones it locks get them again.
        presets = self.addSkel()
        for name in ("status", "access", "roles"):
            if getattr(presets, name).readOnly:
                skel[name] = presets[name]

    def onEdited(self, skel):
        super().onEdited(skel)

        # In case the user is set to inactive, kill all sessions
        if self.is_active(skel) is False:
            session.kick_user(skel["key"])

        # Otherwise, update the user entity cached in all the user's sessions
        else:
            if skel.accessedValues.get("password"):
                self.revoke_account_access(skel)

            session.update_session_user(skel["key"])

    def revoke_account_access(self, skel: skeleton.SkeletonInstance) -> None:
        """
        Ends all sessions of the account *skel* except the current one and removes its open password recovery keys.
        Called once its password has changed.
        """
        current_session = current.session.get()
        session.kick_user(
            skel["key"],
            keep=current_session.cookie_key if current_session is not None else None,
        )

        # A password recovery key stays valid for 15 minutes. If someone obtained one, e.g. through a compromised
        # mailbox, and the owner changes the password meanwhile, the still open key could be used to overwrite the
        # password right away. Therefore, the open recovery keys of the account are deleted on a password change.
        # They carry the "user_name" given as custom data to securitykey.create() in UserPassword.pwrecover.
        query = db.Query(securitykey.SECURITYKEY_KINDNAME).filter("user_name =", skel["name"].lower())
        db.delete(list(query.iter(keys_only=True)))

    def onDeleted(self, skel):
        super().onDeleted(skel)
        # Invalidate all sessions of that user
        session.kick_user(skel["key"])


@tasks.StartupTask
def createNewUserIfNotExists():
    """
        Create a new Admin user, if the userDB is empty
    """
    if (
        (user_module := getattr(conf.main_app.vi, "user", None))
        and isinstance(user_module, User)
        and "addSkel" in dir(user_module)
        and "validAuthenticationMethods" in dir(user_module)
        # UserPassword must be one of the primary login methods
        and any(
            issubclass(provider[0], UserPassword)
            for provider in user_module.validAuthenticationMethods
        )
    ):
        if not db.Query(user_module.addSkel().kindName).getEntry():  # There's currently no user in the database
            addSkel = skeleton.skeletonByKind(user_module.addSkel().kindName)()  # Ensure we have the full skeleton
            uname = f"""admin@{conf.instance.project_id}.appspot.com"""
            pw = utils.string.random(13)
            addSkel["name"] = uname
            addSkel["status"] = Status.ACTIVE  # Ensure it's enabled right away
            addSkel["access"] = ["root"]
            addSkel["password"] = pw

            try:
                addSkel.write()
            except Exception as e:
                logging.critical(f"Something went wrong when trying to add admin user {uname!r} with Password {pw!r}")
                logging.exception(e)
                return

            msg = f"ViUR created a new admin-user for you!\nUsername: {uname}\nPassword: {pw}"

            logging.warning(msg)
            email.send_email_to_admins("New ViUR password", msg)


# DEPRECATED ATTRIBUTES HANDLING

def __getattr__(attr):
    match attr:
        case "userSkel":
            msg = f"Use of `userSkel` is deprecated; Please use `UserSkel` instead!"
            warnings.warn(msg, DeprecationWarning, stacklevel=2)
            logging.warning(msg)
            return UserSkel

    return super(__import__(__name__).__class__).__getattr__(attr)
