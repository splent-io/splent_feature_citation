"""CitationService: what a feature asks of citation, by the service
locator, without importing it. dataset asks it once it hands its BibTeX, its
QR codes, its FAIR descriptions and its landing's signposting over (README,
"Taking over from dataset"):

    citation = optional_service("CitationService")
    if citation is not None:
        return citation.response(dataset, "bibtex", download=True)
"""

from __future__ import annotations

from flask import url_for

from splent_io.splent_feature_citation import (
    formats,
    identity,
    metadata,
    qr,
    throttle,
)
from splent_io.splent_feature_citation.record import record_of
from splent_io.splent_feature_citation.works import citation_key


class CitationService:
    """Stateless: any instance answers for any dataset."""

    def record(self, dataset, base: str | None = None):
        return record_of(dataset, base)

    def render(self, dataset, fmt: str, base: str | None = None) -> str:
        """``dataset`` in the format ``fmt`` names (formats.py)."""
        chosen = formats.get_format(fmt)
        if chosen is None:
            raise KeyError(fmt)
        return chosen.render(record_of(dataset, base))

    def bibtex(self, dataset) -> str:
        return self.render(dataset, "bibtex")

    def citation_text(self, dataset) -> str:
        """The line a tombstone keeps: authors, year, title, publisher, DOI."""
        return self.render(dataset, "text").strip()

    def response(self, dataset, fmt: str, download: bool = False, filename=None):
        """``dataset`` in ``fmt`` as a response, as /datasets/<id>/cite/<fmt>
        answers: named after its entry, or ``filename``; a 429 for an
        address past the hub's limit of costly answers (throttle.py)."""
        from flask import make_response

        chosen = formats.get_format(fmt)
        if chosen.costly:
            try:
                throttle.spend()
            except throttle.TooMany as error:
                return throttle.refused(error)
        record = record_of(dataset)
        resp = make_response(chosen.render(record))
        resp.headers["Content-Type"] = chosen.content_type
        disposition = "attachment" if download else "inline"
        name = filename or citation_key(record.work())
        resp.headers["Content-Disposition"] = (
            f'{disposition}; filename="{name}.{chosen.extension}"'
        )
        return resp

    def negotiate(self, accept):
        """The description an Accept header asks for (a Format), or None
        for a page: the landing's content negotiation."""
        return formats.negotiate(accept)

    def link_header(self, dataset, base: str | None = None) -> str:
        """The signposting Link header of the landing (CT-1, CT-4)."""
        record = record_of(dataset, base)
        described_by = [
            (
                url_for(
                    "citation.cite_dataset",
                    dataset_id=dataset.id,
                    fmt=f.key,
                    _external=True,
                ),
                f.media_type,
            )
            for f in formats.descriptions()
        ]
        return metadata.link_header(record, described_by)

    def qr_response(self, dataset, fmt: str = "png", download: bool = False):
        """The QR code of ``dataset``, cached, with its ETag (CT-3)."""
        return qr.response(
            identity.cite_as(dataset), fmt, download, f"dataset_{dataset.id}_qr"
        )

    def canonical_landing(self, dataset, base: str | None = None) -> str | None:
        return identity.landing_url(dataset, base)

    def cite_as(self, dataset, base: str | None = None) -> str | None:
        """What the dataset is cited as: its DOI's address, else its
        landing (CT-4)."""
        return identity.cite_as(dataset, base)

    def latest_for_concept(self, doi: str):
        """The newest public version of the lineage of a concept DOI, or
        None: what /doi/<concept DOI> answers 302 to (CT-4)."""
        return identity.latest_for_concept(doi)
