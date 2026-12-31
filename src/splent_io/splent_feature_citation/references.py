"""The hub's references (models.py): checked, loaded from a product's file,
and written in every format that cites (CT-2).

A product keeps its references in a TOML file, one table per reference,
and names it in CITATION_REFERENCES_FILE (a path from the product's
package, as its templates are); the seeder and ``splent feature:citation
references-load`` load it, updating each reference by its key:

    [[reference]]
    key = "acmehub"
    label = "AcmeHub"
    title = "AcmeHub: A data repository built from reusable features"
    authors = ["Doe, Jane", "Roe, Ana B."]
    container = "Journal of Examples"
    pages = "112150"
    year = 2024
    issn = "0164-1212"
    doi = "https://doi.org/10.5555/acmehub.2024.1"

An author is "Family, Given", or a table with ``given`` and ``family``, or
with ``name`` for an organisation. The DOI is kept bare, whichever way it is
written, and the ISSN only when its check digit holds: a reference that
breaks either is refused, with the reason, and nothing of the file loads.
"""

from __future__ import annotations

import os
import tomllib

from flask import current_app

from splent_framework.db import db
from splent_io.splent_feature_citation.models import Reference
from splent_io.splent_feature_citation.repositories import ReferenceRepository
from splent_io.splent_feature_citation.works import Person, Work, bare_doi

KINDS = ("article", "dataset", "software")
FIELDS = (
    "label",
    "kind",
    "title",
    "authors",
    "container",
    "volume",
    "issue",
    "pages",
    "year",
    "publisher",
    "doi",
    "issn",
    "url",
    "keywords",
)


class InvalidReference(ValueError):
    pass


def valid_issn(issn: str) -> bool:
    """An ISSN, NNNN-NNNC, whose check digit C holds (ISO 3297)."""
    digits = issn.replace("-", "").upper()
    if len(digits) != 8 or not digits[:7].isdigit():
        return False
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1)))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


def _author(raw) -> dict:
    if isinstance(raw, str):
        family, comma, given = raw.partition(",")
        if comma and given.strip():
            return {"family": family.strip(), "given": given.strip()}
        return {"name": raw.strip()}
    if isinstance(raw, dict) and (raw.get("family") or raw.get("name")):
        return {
            k: str(v).strip()
            for k, v in raw.items()
            if k in ("given", "family", "name")
        }
    raise InvalidReference(f"An author is a name or a table, not {raw!r}.")


def clean(entry: dict) -> dict:
    """The fields of a reference as they are stored, or InvalidReference."""
    key = str(entry.get("key") or "").strip()
    title = str(entry.get("title") or "").strip()
    if not key or not title:
        raise InvalidReference("A reference needs a key and a title.")
    authors = [_author(author) for author in entry.get("authors") or []]
    if not authors:
        raise InvalidReference(f"{key}: a reference needs its authors.")
    kind = str(entry.get("kind") or "article")
    if kind not in KINDS:
        raise InvalidReference(f"{key}: the kind is one of {', '.join(KINDS)}.")
    doi = None
    if entry.get("doi"):
        doi = bare_doi(str(entry["doi"]))
        if doi is None:
            raise InvalidReference(f"{key}: {entry['doi']!r} is no DOI.")
    issn = str(entry.get("issn") or "").strip().upper() or None
    if issn and not valid_issn(issn):
        raise InvalidReference(f"{key}: {issn} is no ISSN (its check digit fails).")
    year = entry.get("year")
    if year is not None and not isinstance(year, int):
        raise InvalidReference(f"{key}: the year is a number.")
    return {
        "key": key,
        "label": str(entry.get("label") or title)[:64],
        "kind": kind,
        "title": title,
        "authors": authors,
        "container": entry.get("container"),
        "volume": str(entry["volume"]) if entry.get("volume") is not None else None,
        "issue": str(entry["issue"]) if entry.get("issue") is not None else None,
        "pages": str(entry["pages"]) if entry.get("pages") is not None else None,
        "year": year,
        "publisher": entry.get("publisher"),
        "doi": doi,
        "issn": issn,
        "url": entry.get("url"),
        "keywords": [str(k) for k in entry.get("keywords") or []] or None,
    }


def load(entries: list[dict]) -> list[Reference]:
    """Store ``entries``, each updating the reference of its key, in their
    order. All of them or none."""
    cleaned = [clean(entry) for entry in entries]
    repository = ReferenceRepository()
    stored = []
    for position, fields in enumerate(cleaned):
        reference = repository.of_key(fields["key"])
        if reference is None:
            reference = Reference(key=fields["key"])
            db.session.add(reference)
        for name in FIELDS:
            setattr(reference, name, fields[name])
        reference.position = position
        stored.append(reference)
    db.session.commit()
    return stored


def read_file(path: str) -> list[dict]:
    with open(path, "rb") as handle:
        return list(tomllib.load(handle).get("reference") or [])


def product_file() -> str | None:
    """The file CITATION_REFERENCES_FILE names, from the product's package,
    or None when it names none."""
    from splent_framework.params import param

    name = str(param("citation", "CITATION_REFERENCES_FILE") or "").strip()
    if not name:
        return None
    return name if os.path.isabs(name) else os.path.join(current_app.root_path, name)


def listed() -> list[Reference]:
    return ReferenceRepository().in_order()


def find(key: str) -> Reference | None:
    return ReferenceRepository().of_key(key)


def any_listed() -> bool:
    """Whether the hub lists any reference of its own: the header's "Cite
    us!" leads somewhere only then (UXA-44). Asked once a request; a
    database without the table answers no."""
    from flask import g, has_request_context

    if has_request_context() and "citation_any_listed" in g:
        return g.citation_any_listed
    try:
        found = ReferenceRepository().any()
    except Exception:  # noqa: BLE001 - the header must draw whatever happens
        db.session.rollback()
        found = False
    if has_request_context():
        g.citation_any_listed = found
    return found


def work_of(reference: Reference) -> Work:
    people = []
    for author in reference.authors or []:
        if author.get("family"):
            given, family = author.get("given"), author["family"]
            name = f"{given} {family}" if given else family
            people.append(Person(name=name, given=given, family=family))
        else:
            people.append(Person(name=author.get("name", ""), organization=True))
    return Work(
        kind=reference.kind,
        title=reference.title,
        creators=tuple(people),
        year=reference.year,
        publisher=reference.publisher,
        container=reference.container,
        volume=reference.volume,
        issue=reference.issue,
        pages=reference.pages,
        doi=reference.doi,
        url=reference.url,
        issn=reference.issn,
        keywords=tuple(reference.keywords or ()),
        key=reference.key,
    )
