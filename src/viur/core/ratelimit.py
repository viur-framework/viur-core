import datetime

from viur.core import current, db, errors, utils
from viur.core.tasks import PeriodicTask, DeleteEntitiesIter
import typing as t
from datetime import timedelta


class RateLimit(object):
    """
        This class is used to restrict access to certain functions to *maxRate* calls per minute.

        Usage: Create an instance of this object in you modules __init__ function. then call
        isQuotaAvailable before executing the action to check if there is quota available and
        after executing the action decrementQuota.

    """
    rateLimitKind = "viur-ratelimit"

    def __init__(self, resource: str, maxRate: int, minutes: int, method: t.Literal["ip", "user"]):
        """
        Initializes a new RateLimit gate.

        :param resource: Name of the resource to protect
        :param maxRate: Amount of tries allowed in the give time-span
        :param minutes: Length of the time-span in minutes
        :param method: Lock by IP or by the current user
        """
        super(RateLimit, self).__init__()
        self.resource = resource
        self.maxRate = maxRate
        self.minutes = minutes
        self.steps = min(minutes, 5)
        self.secondsPerStep = 60 * (float(minutes) / float(self.steps))
        assert method in ["ip", "user"], "method must be 'ip' or 'user'"
        self.useUser = method == "user"

    def _getEndpointKey(self) -> db.Key | str:
        """
        :warning:
            It's invalid to call _getEndpointKey if method is set to user and there's no user logged in!

        :return: the key associated with the current endpoint (it's IP or the key of the current user)
        """
        if self.useUser:
            user = current.user.get()
            assert user, "Cannot decrement usage from guest!"
            return user["key"]
        else:
            remoteAddr = current.request.get().request.remote_addr
            if "::" in remoteAddr:  # IPv6 in shorted form
                remoteAddr = remoteAddr.split(":")
                blankIndex = remoteAddr.index("")
                missigParts = ["0000"] * (8 - len(remoteAddr))
                remoteAddr = remoteAddr[:blankIndex] + missigParts + remoteAddr[blankIndex + 1:]
                return ":".join(remoteAddr[:4])
            elif ":" in remoteAddr:  # It's IPv6, so we remove the last 64 bits (interface id)
                # as it is easily controlled by the user
                return ":".join(remoteAddr.split(":")[:4])
            else:  # It's IPv4, simply return that address
                return remoteAddr

    def _getCurrentTimeKey(self) -> str:
        """
        :return: the current lockperiod used in second position of the memcache key
        """
        dateTime = utils.utcNow()
        key = dateTime.strftime("%Y-%m-%d-%%s")
        secsinceMidnight = (dateTime - dateTime.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds()
        currentStep = int(secsinceMidnight / self.secondsPerStep)
        return key % currentStep

    def decrementQuota(self, *, key: t.Optional[db.Key | str] = None) -> str:
        """
        Removes one attempt from the pool of available Quota for that user/ip

        :param key: Count for this key instead of the IP or the current user, e.g. an account not logged in yet.
        :return: The counter of this attempt, to give it back with :meth:`incrementQuota`.
        """

        def updateTxn(cacheKey: str) -> None:
            key = db.Key(self.rateLimitKind, cacheKey)
            obj = db.get(key)
            if obj is None:
                obj = db.Entity(key)
                obj["value"] = 0
            obj["value"] += 1
            obj["expires"] = utils.utcNow() + timedelta(minutes=2 * self.minutes)
            db.put(obj)

        lockKey = f"{self.resource}-{key or self._getEndpointKey()}-{self._getCurrentTimeKey()}"
        db.run_in_transaction(updateTxn, lockKey)
        return lockKey

    def incrementQuota(self, counter: str) -> None:
        """
        Gives an attempt removed by :meth:`decrementQuota` back to the pool of available Quota.

        This allows to count an attempt before the action, so parallel requests cannot get around the limit, and to
        give it back when the action succeeded, so only failed attempts count.

        :param counter: The counter returned by :meth:`decrementQuota`; the attempt is given back to the same period,
            even when the current one has changed meanwhile.
        """

        def updateTxn(cacheKey: str) -> None:
            if (obj := db.get(db.Key(self.rateLimitKind, cacheKey))) and obj["value"] > 0:
                obj["value"] -= 1
                db.put(obj)

        db.run_in_transaction(updateTxn, counter)

    def isQuotaAvailable(self, *, key: t.Optional[db.Key | str] = None) -> bool:
        """
        Checks if there's currently quota available for the current user/ip
        :param key: Check the quota of this key instead of the IP or the current user, see decrementQuota.
        :return: True if there's quota available, False otherwise
        """
        endPoint = key or self._getEndpointKey()
        currentDateTime = utils.utcNow()
        secSinceMidnight = (currentDateTime - currentDateTime.replace(hour=0, minute=0, second=0,
                                                                      microsecond=0)).total_seconds()
        currentStep = int(secSinceMidnight / self.secondsPerStep)
        keyBase = currentDateTime.strftime("%Y-%m-%d-%%s")
        cacheKeys = []
        for x in range(0, self.steps):
            cacheKeys.append(
                db.Key(self.rateLimitKind, f"{self.resource}-{endPoint}-{keyBase % (currentStep - x)}"))
        tmpRes = db.get(cacheKeys)
        return sum([x["value"] for x in tmpRes if x and currentDateTime < x["expires"]]) <= self.maxRate

    def assertQuotaIsAvailable(self, setRetryAfterHeader: bool = True, *, key: t.Optional[db.Key | str] = None) -> bool:
        """Assert quota is available.

        If not quota is available a :class:`viur.core.errors.TooManyRequests`
        exception will be raised.

        :param setRetryAfterHeader: Set the Retry-After header on the
            current request response, if the quota is exceeded.
        :param key: Check the quota of this key instead of the IP or the current user, see decrementQuota.
        :return: True if quota is available.
        :raises: :exc:`viur.core.errors.TooManyRequests`, if no quote is available.
        """
        if self.isQuotaAvailable(key=key):
            return True
        if setRetryAfterHeader:
            current.request.get().response.headers["Retry-After"] = str(self.minutes * 60)

        raise errors.TooManyRequests(
            f"{self.maxRate} requests allowed per {self.minutes} minute(s). Try again later."
        )


@PeriodicTask(interval=datetime.timedelta(hours=1))
def cleanOldRateLocks(*args, **kwargs) -> None:
    DeleteEntitiesIter.startIterOnQuery(db.Query(RateLimit.rateLimitKind).filter("expires <", utils.utcNow()))
