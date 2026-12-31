"""The answers that hand over a dataset, or a reference, in a format."""

from __future__ import annotations

from flask import make_response

from splent_io.splent_feature_citation import formats, throttle
from splent_io.splent_feature_citation.record import record_of
from splent_io.splent_feature_citation.works import citation_key


def text_response(body: str, fmt, filename: str, download: bool = False):
    """``body``, written in ``fmt``, shown or as a file."""
    resp = make_response(body)
    resp.headers["Content-Type"] = fmt.content_type
    disposition = "attachment" if download else "inline"
    resp.headers["Content-Disposition"] = (
        f'{disposition}; filename="{filename}.{fmt.extension}"'
    )
    return resp


def dataset_response(dataset, key: str, download: bool = False, filename=None):
    """``dataset`` in the format ``key`` names, or a 429 for an address past
    the hub's limit of costly answers (throttle.py)."""
    fmt = formats.get_format(key)
    if fmt.costly:
        try:
            throttle.spend()
        except throttle.TooMany as error:
            return throttle.refused(error)
    record = record_of(dataset)
    return text_response(
        fmt.render(record), fmt, filename or citation_key(record.work()), download
    )
