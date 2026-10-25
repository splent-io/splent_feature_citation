"""What the hub says of a published dataset, once, for every format that
cites it or describes it (CT-1).

dataset's FAIR metadata wrote each serialisation on its own, with the
dataset's creation date for its publication, version 1 for every version
and two cite-as links when the dataset named an article. Here a Record is
built from the dataset and every format reads it: the same authors, dates,
version, license and identifiers, whatever the format.

- The dates are real: issued is when the version was published
  (``published_at``), created when its draft was made, modified when it
  last changed.
- A version names its concept DOI (IsVersionOf), the version before it
  (IsNewVersionOf) and the one after it (IsPreviousVersionOf).
- The article a dataset supplements is named only when its DOI, or its
  http address, can be read in the field (dataset's article_identifier).
- What a file is comes from dataset's registry of formats, which the
  features that know a file type fill (uvl registers the UVL model's).
- The description is its words (dataset's ``description_text``: Markdown
  or inherited HTML, rendered and cleaned, D21), and as markup what the
  dataset page draws (``description_html``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import quote

from markupsafe import Markup

from splent_io.splent_feature_citation import identity
from splent_io.splent_feature_citation.works import Person, Work


@dataclass(frozen=True)
class Distribution:
    name: str
    url: str
    size: int
    media_type: str
    conforms_to: str | None = None


@dataclass(frozen=True)
class Related:
    """An identifier the record is related to, as DataCite names it."""

    identifier: str
    scheme: str  # "DOI" or "URL"
    relation: str  # IsVersionOf, IsNewVersionOf, IsSupplementTo...

    @property
    def url(self) -> str:
        return (
            f"https://doi.org/{self.identifier}"
            if self.scheme == "DOI"
            else self.identifier
        )


@dataclass(frozen=True)
class Record:
    dataset_id: int
    title: str
    description_html: str
    description: str
    creators: tuple[Person, ...]
    anonymous: bool
    publisher: str
    publisher_url: str
    landing: str
    cite_as: str
    doi: str | None
    pid: str | None
    pid_scheme: str | None
    concept_doi: str | None
    version: str
    issued: date | None
    created: date | None
    modified: date | None
    keywords: tuple[str, ...]
    license_spdx: str
    license_name: str
    license_url: str
    record_url: str | None
    distributions: tuple[Distribution, ...]
    media_types: tuple[str, ...]
    specifications: tuple[str, ...]
    related: tuple[Related, ...] = ()
    previous: str | None = None
    next: str | None = None
    latest: str | None = None
    language: str = "en"
    extra: dict = field(default_factory=dict)

    @property
    def year(self) -> int | None:
        return self.issued.year if self.issued else None

    def work(self) -> Work:
        """The record as a citation reads it."""
        return Work(
            kind="dataset",
            title=self.title,
            creators=self.creators,
            year=self.year,
            issued=self.issued,
            publisher=self.publisher,
            version=self.version,
            doi=self.doi,
            url=None if self.doi else self.landing,
            keywords=self.keywords,
            abstract=self.description,
            key=f"dataset{self.dataset_id}",
            anonymous=self.anonymous,
        )


def _day(moment) -> date | None:
    if moment is None:
        return None
    return moment.date() if isinstance(moment, datetime) else moment


def _plain(html: str | None) -> str:
    return " ".join(Markup(html or "").striptags().split())


def _description(meta) -> tuple[str, str]:
    """(markup, words) of the description: dataset 0.13.0 renders it from
    its format; an older one stores HTML."""
    if hasattr(meta, "description_text"):
        return str(meta.description_html), meta.description_text
    return meta.description or "", _plain(meta.description)


def _person(author) -> Person:
    orcid = (getattr(author, "orcid", None) or "").strip() or None
    return Person(
        name=(author.name or "").strip(),
        # dataset 0.9.0 keeps the names apart; an older one, the name alone.
        given=getattr(author, "given_name", None) or None,
        family=getattr(author, "family_name", None) or None,
        orcid=orcid,
        affiliation=(getattr(author, "affiliation", None) or "").strip() or None,
    )


def _distributions(dataset, base: str) -> tuple[Distribution, ...]:
    """Each file and where to get it: under the DOI, or hubfile's raw
    address for a dataset whose identifier is not one."""
    from splent_io.splent_feature_dataset.fair_metadata import file_format

    doi = dataset.ds_meta_data.dataset_doi
    out = []
    for hubfile in dataset.files():
        name = quote(hubfile.name, safe="")
        fmt = file_format(hubfile)
        out.append(
            Distribution(
                name=hubfile.name,
                url=(
                    f"{base}/doi/{doi}/files/raw/{name}"
                    if doi
                    else f"{base}/hubfiles/raw/{hubfile.id}/{name}"
                ),
                size=int(hubfile.size or 0),
                media_type=fmt.media_type,
                conforms_to=fmt.conforms_to,
            )
        )
    return tuple(out)


def _doi_of(dataset) -> str | None:
    return dataset.ds_meta_data.dataset_doi or None


def record_of(dataset, base: str | None = None) -> Record:
    """The Record of a published dataset."""
    from splent_io.splent_feature_dataset import fair_metadata
    from splent_io.splent_feature_dataset.models import public_authors
    from splent_io.splent_feature_dataset.publication import DOI

    base = (base or identity.site_root()).rstrip("/")
    meta = dataset.ds_meta_data
    publisher = fair_metadata.site_publisher(base)
    license_ = fair_metadata.dataset_license()
    pid, scheme = fair_metadata.dataset_pid(dataset)
    versions = identity.versions_of(dataset)

    related = []
    if versions.concept_doi and versions.concept_doi != meta.dataset_doi:
        related.append(Related(versions.concept_doi, "DOI", "IsVersionOf"))
    for neighbour, relation in (
        (versions.previous, "IsNewVersionOf"),
        (versions.next, "IsPreviousVersionOf"),
    ):
        if neighbour is not None and _doi_of(neighbour):
            related.append(Related(_doi_of(neighbour), "DOI", relation))
    source = fair_metadata.record_url(dataset)
    if source:
        related.append(Related(source, "URL", "IsIdenticalTo"))
    article = fair_metadata.article_identifier(meta)
    if article:
        related.append(
            Related(article[0], "DOI" if article[1] == DOI else "URL", "IsSupplementTo")
        )

    description_html, description = _description(meta)
    distributions = _distributions(dataset, base)
    formats = fair_metadata.dataset_formats(dataset)
    anonymous = not public_authors(dataset) and (
        dataset.is_anonymous() or bool(getattr(meta, "dataset_anonymous", False))
    )
    return Record(
        dataset_id=dataset.id,
        title=(meta.title or "").strip(),
        description_html=description_html,
        description=description,
        creators=tuple(_person(a) for a in public_authors(dataset)),
        anonymous=anonymous,
        publisher=publisher.name,
        publisher_url=publisher.url,
        landing=identity.landing_url(dataset, base) or base,
        cite_as=identity.cite_as(dataset, base) or base,
        doi=meta.dataset_doi or None,
        pid=pid,
        pid_scheme=scheme,
        concept_doi=versions.concept_doi,
        version=str(dataset.dataset_version or 1),
        issued=_day(getattr(dataset, "published_at", None) or dataset.created_at),
        created=_day(dataset.created_at),
        modified=_day(getattr(dataset, "updated_at", None) or dataset.created_at),
        keywords=tuple(fair_metadata.normalized_keywords(meta.tags)),
        license_spdx=license_.spdx,
        license_name=license_.name,
        license_url=license_.url,
        record_url=source,
        distributions=distributions,
        media_types=tuple(dict.fromkeys(f.media_type for f in formats)),
        specifications=tuple(f.conforms_to for f in formats if f.conforms_to),
        related=tuple(related),
        previous=identity.landing_url(versions.previous, base)
        if versions.previous
        else None,
        next=identity.landing_url(versions.next, base) if versions.next else None,
        latest=identity.landing_url(versions.latest, base) if versions.latest else None,
    )
