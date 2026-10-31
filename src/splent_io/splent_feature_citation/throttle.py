"""The limit on the answers that cost the most (CT-3): a QR code drawn,
and the RDF of a dataset (Turtle and RDF/XML, rdflib's work).

What is answered from a cache costs nothing and is never counted: a QR the
cache holds, a browser's 304. Each costly answer counts against the address
that asked, CITATION_COSTLY_PER_MINUTE of them a minute (0 for no limit);
past it the answer is a 429 with Retry-After. The count is the framework's
(splent_framework.ratelimit), shared by every worker of every container.
"""

from __future__ import annotations

from flask import jsonify

from splent_framework.params import param
from splent_framework.ratelimit import SharedThrottle, bucket_key, client_ip

WINDOW_SECONDS = 60

_throttle = SharedThrottle(
    "citation.costly", max_attempts=0, window_seconds=WINDOW_SECONDS
)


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
    _throttle.max_attempts = budget
    key = bucket_key("citation", client_ip())
    wait = _throttle.retry_after(key)
    if wait:
        raise TooMany(wait)
    _throttle.record(key)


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
    _throttle.reset()
