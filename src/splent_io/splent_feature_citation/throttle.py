"""The limit on the answers that cost the most (CT-3): a QR code drawn,
and the RDF of a dataset (Turtle and RDF/XML, rdflib's work).

What is answered from a cache costs nothing and is never counted: a QR the
cache holds, a browser's 304. Each costly answer counts against the address
that asked, CITATION_COSTLY_PER_MINUTE of them a minute (0 for no limit);
past it the answer is a 429 with Retry-After. The count is auth's shared
throttle, in the product's database, so every worker of every container
sees one budget per address; without its table it counts in the process.
"""

from __future__ import annotations

from flask import jsonify, request

from splent_framework.params import param

WINDOW_SECONDS = 60

_throttle = None


def _shared():
    global _throttle
    if _throttle is None:
        from splent_io.splent_feature_auth.throttle import SharedThrottle

        _throttle = SharedThrottle(
            "citation.costly", max_attempts=0, window_seconds=WINDOW_SECONDS
        )
    return _throttle


class TooMany(Exception):
    """An address past its costly answers of the minute."""

    def __init__(self, retry_after: int):
        super().__init__(retry_after)
        self.retry_after = retry_after


def spend() -> None:
    """Count one costly answer for the address of the request, or TooMany
    when it has spent the minute's."""
    budget = int(param("citation", "CITATION_COSTLY_PER_MINUTE") or 0)
    if budget <= 0:
        return
    from splent_io.splent_feature_auth.throttle import bucket_key

    throttle = _shared()
    throttle.max_attempts = budget
    key = bucket_key("citation", request.remote_addr or "unknown")
    wait = throttle.retry_after(key)
    if wait:
        raise TooMany(wait)
    throttle.record_failure(key)


def refused(error: TooMany):
    """The 429 of an address past its limit."""
    response = jsonify(
        {
            "error": "Too many requests from this address. Wait a minute.",
            "code": "rate_limited",
        }
    )
    response.status_code = 429
    response.headers["Retry-After"] = str(error.retry_after)
    return response


def reset() -> None:
    """Forget every count, for the tests."""
    if _throttle is not None:
        _throttle.reset()
