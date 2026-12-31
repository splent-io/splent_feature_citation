"""The identity of a dataset (CT-4): its one landing, what it is cited as,
and where it stands among the versions of its lineage.

- The landing is ``/doi/<doi>/``, with the slash, the form published
  citations and QR codes carry; a dataset whose identifier is no DOI has
  the landing its provider names (local_publication's ``/records/<pid>/``).
- It is cited as its DOI's doi.org address, a version's own DOI.
- Its versions are the public ones of its lineage, oldest first: the one
  before it, the one after it and the newest, the version relations of its
  metadata and its signposting, and what a concept DOI resolves to.

The landing route is dataset's, so the 301 from the form without the slash
and the 302 of a concept DOI to its newest version are dataset's to answer;
latest_for_concept() is what it asks.
"""

from __future__ import annotations

from dataclasses import dataclass


def site_root() -> str:
    """The address of the hub, the framework's (splent_framework.urls): the
    deployment's SERVER_NAME whatever the request's Host says, else the
    request's own."""
    from splent_framework.urls import site_root as framework_site_root

    return framework_site_root()


def landing_url(dataset, base: str | None = None) -> str | None:
    """The one landing of a published dataset, or None for a draft."""
    from splent_io.splent_feature_dataset.fair_metadata import provider_landing

    doi = dataset.ds_meta_data.dataset_doi
    if doi:
        return f"{(base or site_root()).rstrip('/')}/doi/{doi}/"
    return provider_landing(dataset)


def cite_as(dataset, base: str | None = None) -> str | None:
    """What a dataset is cited as: its DOI's address, else its landing."""
    doi = dataset.ds_meta_data.dataset_doi
    return f"https://doi.org/{doi}" if doi else landing_url(dataset, base)


def is_citable(dataset) -> bool:
    """A dataset anyone may read, with its identifier: published."""
    from splent_io.splent_feature_dataset.access import DatasetAccessPolicy

    return (
        dataset is not None
        and DatasetAccessPolicy.is_public(dataset)
        and dataset.is_synchronized()
    )


def public_datasets():
    """Every version anyone may read, the oldest first."""
    from splent_io.splent_feature_citation.repositories import DatasetRepository
    from splent_io.splent_feature_dataset.access import DatasetAccessPolicy

    return DatasetRepository().listed(DatasetAccessPolicy.listed_clause())


@dataclass(frozen=True)
class Versions:
    """Where a version stands in its lineage, among its public versions."""

    all: tuple
    previous: object = None
    next: object = None
    latest: object = None
    concept_doi: str | None = None

    @property
    def is_latest(self) -> bool:
        return self.latest is None


def versions_of(dataset) -> Versions:
    """The public versions of ``dataset``'s lineage, oldest first, and its
    neighbours among them. ``latest`` is the newest when it is another."""
    public = tuple(v for v in dataset.all_versions() if is_citable(v))
    ids = [v.id for v in public]
    if dataset.id not in ids:
        return Versions(public, concept_doi=dataset.get_concept_doi())
    at = ids.index(dataset.id)
    return Versions(
        public,
        previous=public[at - 1] if at > 0 else None,
        next=public[at + 1] if at + 1 < len(public) else None,
        latest=public[-1] if public[-1].id != dataset.id else None,
        concept_doi=dataset.get_concept_doi(),
    )


def latest_for_concept(doi: str):
    """The newest public version of the lineage whose concept DOI is
    ``doi``, or None when ``doi`` is no concept DOI the hub knows: what
    ``/doi/<concept DOI>`` answers 302 to (CT-4)."""
    from splent_framework.services.service_locator import service_proxy

    lineage = service_proxy("LineageService").get_lineage_by_concept_doi(doi)
    public = [version for version in lineage if is_citable(version)]
    return public[-1] if public else None
