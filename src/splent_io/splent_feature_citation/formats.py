"""The formats a dataset is cited and described in, by key (CT-1).

| Key | What | Media type |
|---|---|---|
| ``bibtex`` | BibTeX | application/x-bibtex |
| ``ris`` | RIS | application/x-research-info-systems |
| ``apa`` | APA 7, a line of text | text/plain |
| ``text`` | How to cite it in a sentence | text/plain |
| ``csl`` | CSL-JSON | application/vnd.citationstyles.csl+json |
| ``datacite`` | DataCite JSON | application/vnd.datacite.datacite+json |
| ``jsonld`` | schema.org JSON-LD | application/ld+json |
| ``turtle`` | RDF, Turtle | text/turtle |
| ``rdfxml`` | RDF, RDF/XML | application/rdf+xml |

The citations (``work`` given) also write the hub's own references, its
"Cite us"; the descriptions (``describes``) are what the landing's
signposting names and its content negotiation answers with, each also for
the other media types it is asked by (``aliases``: Turtle for the
application/x-turtle that version 2.12 answered). The RDF ones are ``costly``,
rdflib's work, which the hub's limit counts (throttle.py, CT-3). A feature
adds a format with register_format, from its init_feature; registering a
key again replaces it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from splent_io.splent_feature_citation import metadata, works


@dataclass(frozen=True)
class Format:
    key: str
    label: str
    media_type: str
    extension: str
    #: ``render(record)``: the text of a dataset's Record in this format.
    render: object
    #: ``work(work)``: the text of a Work, for a format that cites.
    work: object = None
    describes: bool = False
    order: int = 100
    #: The other media types a request may ask this description by.
    aliases: tuple = ()
    #: Whether answering it costs enough for the hub's limit to count it.
    costly: bool = False

    @property
    def content_type(self) -> str:
        return f"{self.media_type}; charset=utf-8"


_formats: dict[str, Format] = {}


def register_format(
    key: str,
    label: str,
    media_type: str,
    extension: str,
    render=None,
    *,
    work=None,
    describes: bool = False,
    order: int = 100,
    aliases: tuple = (),
    costly: bool = False,
) -> None:
    if render is None:
        if work is None:
            raise ValueError(f"The format {key} renders nothing.")

        def render(record, write=work):
            return write(record.work())

    _formats[key] = Format(
        key,
        label,
        media_type,
        extension,
        render,
        work,
        describes,
        order,
        tuple(aliases),
        costly,
    )


def get_format(key: str) -> Format | None:
    return _formats.get(key)


def formats() -> list[Format]:
    return sorted(_formats.values(), key=lambda f: (f.order, f.key))


def citations() -> list[Format]:
    """The formats that cite: a dataset's, and the hub's references'."""
    return [f for f in formats() if f.work is not None]


def descriptions() -> list[Format]:
    """The machine descriptions of a dataset."""
    return [f for f in formats() if f.describes]


def negotiate(accept) -> Format | None:
    """The description a request's Accept asks for, by its media type or an
    alias of it, or None when it asks for a page (werkzeug's MIMEAccept)."""
    by_type = {
        media_type: f
        for f in descriptions()
        for media_type in (f.media_type, *f.aliases)
    }
    best = accept.best_match(["text/html", *by_type], default="text/html")
    return by_type.get(best)


def _json(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


register_format(
    "bibtex", "BibTeX", "application/x-bibtex", "bib", work=works.bibtex, order=10
)
register_format(
    "ris", "RIS", "application/x-research-info-systems", "ris", work=works.ris, order=20
)
register_format("apa", "APA", "text/plain", "txt", work=works.apa, order=30)
register_format("text", "Text", "text/plain", "txt", work=works.text, order=40)
register_format(
    "csl",
    "CSL-JSON",
    "application/vnd.citationstyles.csl+json",
    "json",
    work=lambda work: _json([works.csl(work)]),
    order=50,
)
register_format(
    "datacite",
    "DataCite JSON",
    "application/vnd.datacite.datacite+json",
    "json",
    lambda record: _json(metadata.datacite(record)),
    describes=True,
    order=60,
)
register_format(
    "jsonld",
    "JSON-LD",
    "application/ld+json",
    "jsonld",
    lambda record: _json(metadata.json_ld(record)),
    describes=True,
    order=70,
)
register_format(
    "turtle",
    "Turtle",
    "text/turtle",
    "ttl",
    metadata.turtle,
    describes=True,
    order=80,
    aliases=("application/x-turtle",),
    costly=True,
)
register_format(
    "rdfxml",
    "RDF/XML",
    "application/rdf+xml",
    "rdf",
    metadata.rdf_xml,
    describes=True,
    order=90,
    costly=True,
)
