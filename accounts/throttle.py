"""Small login throttle: blocks a username after too many failed logins.

Counts are kept in Django's cache (a database table in this project), so they
are shared by all workers and survive restarts.
"""

from django.conf import settings
from django.core.cache import cache


def _key(username):
    return "login-fail:" + (username or "").strip().lower()[:150]


def is_locked(username):
    return cache.get(_key(username), 0) >= settings.LOGIN_MAX_FAILURES


def record_failure(username):
    key = _key(username)
    if cache.add(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS):
        return
    try:
        cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)


def reset(username):
    cache.delete(_key(username))
