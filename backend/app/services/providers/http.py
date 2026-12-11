import hashlib
import json
import math
import random
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

import httpx
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.models import ProviderHttpCache, ProviderState
from app.services.providers.types import ProviderError


@dataclass
class FetchResult:
    body: dict | list
    retrieved_at: datetime
    cache_hit: bool


def reject_json_constant(value):
    raise ValueError("Non-standard JSON numeric constant")


class DatabaseHttpStore:
    """Shared TTL cache and request reservations across API/worker processes."""

    def __init__(self, session_factory):
        self.sessions = session_factory

    def get(self, key, now):
        with self.sessions() as session:
            row = session.scalar(
                select(ProviderHttpCache).where(
                    ProviderHttpCache.cache_key == key, ProviderHttpCache.expires_at > now
                )
            )
            return FetchResult(row.body, row.fetched_at, True) if row else None

    def put(self, key, provider, body, fetched_at, ttl):
        with self.sessions.begin() as session:
            session.execute(
                delete(ProviderHttpCache).where(ProviderHttpCache.expires_at < fetched_at)
            )
            stmt = insert(ProviderHttpCache).values(
                cache_key=key,
                provider=provider,
                body=body,
                fetched_at=fetched_at,
                expires_at=fetched_at + timedelta(seconds=ttl),
            )
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["cache_key"],
                    set_={
                        "body": stmt.excluded.body,
                        "fetched_at": stmt.excluded.fetched_at,
                        "expires_at": stmt.excluded.expires_at,
                    },
                )
            )
            excess = (
                select(ProviderHttpCache.id)
                .order_by(ProviderHttpCache.fetched_at.desc())
                .offset(5000)
            )
            session.execute(delete(ProviderHttpCache).where(ProviderHttpCache.id.in_(excess)))

    def reserve(self, provider, now, spacing):
        with self.sessions.begin() as session:
            session.execute(
                insert(ProviderState)
                .values(provider=provider, next_request_at=now, failures=0)
                .on_conflict_do_nothing()
            )
            row = session.scalar(
                select(ProviderState).where(ProviderState.provider == provider).with_for_update()
            )
            wait = max(0, (row.next_request_at - now).total_seconds())
            if wait <= 30:
                row.next_request_at = max(now, row.next_request_at) + timedelta(seconds=spacing)
            return wait

    def defer(self, provider, until, failed=True):
        with self.sessions.begin() as session:
            row = session.scalar(
                select(ProviderState).where(ProviderState.provider == provider).with_for_update()
            )
            if row:
                if failed:
                    row.failures += 1
                    if row.failures >= 3:
                        until = max(until, datetime.now(UTC) + timedelta(seconds=60))
                row.next_request_at = max(row.next_request_at, until)

    def success(self, provider):
        with self.sessions.begin() as session:
            row = session.scalar(select(ProviderState).where(ProviderState.provider == provider))
            if row:
                row.failures = 0


class MemoryHttpStore:
    """Explicitly test-only store. Production wiring always uses PostgreSQL."""

    def __init__(self):
        self.cache, self.next_times = {}, {}
        self.lock = threading.Lock()

    def get(self, key, now):
        value = self.cache.get(key)
        return FetchResult(value[0], value[1], True) if value and value[2] > now else None

    def put(self, key, provider, body, fetched_at, ttl):
        self.cache[key] = (body, fetched_at, fetched_at + timedelta(seconds=ttl))

    def reserve(self, provider, now, spacing):
        with self.lock:
            at = max(now, self.next_times.get(provider, now))
            self.next_times[provider] = at + timedelta(seconds=spacing)
            return (at - now).total_seconds()

    def defer(self, provider, until, failed=True):
        self.next_times[provider] = max(until, self.next_times.get(provider, until))

    def success(self, provider):
        pass


class ProviderHTTP:
    def __init__(self, settings, store, *, transport=None, sleep=time.sleep, clock=None):
        self.settings, self.store, self.sleep = settings, store, sleep
        self.clock = clock or (lambda: datetime.now(UTC))
        self.client = httpx.Client(
            timeout=httpx.Timeout(settings.provider_timeout_seconds),
            follow_redirects=False,
            transport=transport,
            trust_env=False,
            headers={"User-Agent": settings.provider_user_agent},
        )

    def close(self):
        self.client.close()

    def get(self, provider, url, params=None, *, headers=None, ttl=None, validate=None):
        # Credentials affect identity only via a one-way digest; never persist request URLs/headers.
        key = hashlib.sha256(
            json.dumps([provider, url, params, headers], sort_keys=True).encode()
        ).hexdigest()
        cached = self.store.get(key, self.clock())
        if cached:
            if validate:
                validate(cached.body)
            return cached
        spacing = 1.8 if provider == "openaq" else 1.0
        last = ProviderError("PROVIDER_UNAVAILABLE", "Provider could not be reached")
        for attempt in range(self.settings.provider_max_attempts):
            delay = self.store.reserve(provider, self.clock(), spacing)
            if delay > self.settings.provider_max_backoff_seconds:
                raise ProviderError(
                    "PROVIDER_COOLDOWN", "Provider rate-limit/circuit cooldown is active", delay
                )
            if delay:
                self.sleep(delay)
            retry_delay = min(
                2**attempt + random.uniform(0, 0.25), self.settings.provider_max_backoff_seconds
            )
            try:
                response = self.client.get(url, params=params, headers=headers)
                if response.status_code == 429 or 500 <= response.status_code <= 599:
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            retry_delay = max(0, float(retry_after))
                        except ValueError:
                            try:
                                retry_delay = max(
                                    0,
                                    (
                                        parsedate_to_datetime(retry_after) - self.clock()
                                    ).total_seconds(),
                                )
                            except (ValueError, TypeError):
                                pass
                    if not math.isfinite(retry_delay):
                        retry_delay = self.settings.provider_max_backoff_seconds
                    last = ProviderError(
                        "PROVIDER_RATE_LIMITED"
                        if response.status_code == 429
                        else "PROVIDER_HTTP_FAILURE",
                        "Provider returned a retryable HTTP failure",
                        retry_delay,
                    )
                elif response.status_code in (401, 403):
                    raise ProviderError(
                        "PROVIDER_AUTH_REQUIRED", "Provider rejected credentials or access"
                    )
                elif response.status_code != 200:
                    raise ProviderError("PROVIDER_HTTP_REJECTED", "Provider rejected the request")
                else:
                    if len(response.content) > 20_000_000:
                        raise ProviderError(
                            "INVALID_RESPONSE", "Provider response exceeds the safe size limit"
                        )
                    try:
                        body = json.loads(response.content, parse_constant=reject_json_constant)
                    except (ValueError, UnicodeError):
                        raise ProviderError(
                            "INVALID_RESPONSE", "Provider returned malformed JSON"
                        ) from None
                    if not isinstance(body, (dict, list)):
                        raise ProviderError(
                            "INVALID_RESPONSE", "Provider returned an unexpected JSON type"
                        )
                    if validate:
                        validate(body)
                    fetched_at = self.clock()
                    self.store.put(
                        key, provider, body, fetched_at, ttl or self.settings.provider_cache_seconds
                    )
                    self.store.success(provider)
                    return FetchResult(body, fetched_at, False)
            except (httpx.TimeoutException, httpx.TransportError):
                last = ProviderError(
                    "PROVIDER_TIMEOUT_OR_NETWORK", "Provider timed out or network access failed"
                )
            self.store.defer(provider, self.clock() + timedelta(seconds=retry_delay))
            if (
                attempt + 1 == self.settings.provider_max_attempts
                or retry_delay > self.settings.provider_max_backoff_seconds
            ):
                raise last
            if retry_delay:
                self.sleep(retry_delay)
        raise last
