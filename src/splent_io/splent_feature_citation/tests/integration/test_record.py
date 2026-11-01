"""The record of a published dataset and its descriptions (CT-1, CT-4):
real dates, version relations, one cite-as, DataCite JSON that the
schema's rules accept, RDF that reads back, and the signposting of its
landing."""

from dataclasses import replace
from datetime import datetime

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS

from splent_framework.db import db
from splent_io.splent_feature_citation import identity, metadata
from splent_io.splent_feature_citation.record import Distribution, record_of

BASE = "https://hub.example.org"

# DataCite Metadata Schema 4.5, the rules a record of the REST API is held
# to: the mandatory properties and the controlled lists this hub writes.
RELATION_TYPES = [
    "IsCitedBy", "Cites", "IsSupplementTo", "IsSupplementedBy", "IsContinuedBy",
    "Continues", "IsDescribedBy", "Describes", "HasMetadata", "IsMetadataFor",
    "HasVersion", "IsVersionOf", "IsNewVersionOf", "IsPreviousVersionOf", "IsPartOf",
    "HasPart", "IsPublishedIn", "IsReferencedBy", "References", "IsDocumentedBy",
    "Documents", "IsCompiledBy", "Compiles", "IsVariantFormOf", "IsOriginalFormOf",
    "IsIdenticalTo", "IsReviewedBy", "Reviews", "IsDerivedFrom", "IsSourceOf",
    "IsRequiredBy", "Requires", "IsObsoletedBy", "Obsoletes", "Collects",
    "IsCollectedBy",
]  # fmt: skip
IDENTIFIER_TYPES = [
    "ARK", "arXiv", "bibcode", "CSTR", "DOI", "EAN13", "EISSN", "Handle", "IGSN",
    "ISBN", "ISSN", "ISTC", "LISSN", "LSID", "PMID", "PURL", "RRID", "UPC", "URL",
    "URN", "w3id",
]  # fmt: skip
DATACITE_SCHEMA = {
    "type": "object",
    "required": ["data"],
    "properties": {
        "data": {
            "type": "object",
            "required": ["type", "attributes"],
            "properties": {
                "type": {"const": "dois"},
                "attributes": {
                    "type": "object",
                    "required": [
                        "doi",
                        "creators",
                        "titles",
                        "publisher",
                        "publicationYear",
                        "types",
                    ],  # fmt: skip
                    "properties": {
                        "doi": {"type": "string", "pattern": "^10\\.\\d{4,9}/\\S+$"},
                        "url": {"type": "string", "format": "uri"},
                        "creators": {
                            "type": "array",
                            "minItems": 1,
                            "items": {
                                "type": "object",
                                "required": ["name"],
                                "properties": {
                                    "nameType": {
                                        "enum": ["Organizational", "Personal"]
                                    },
                                    "nameIdentifiers": {
                                        "type": "array",
                                        "items": {
                                            "required": [
                                                "nameIdentifier",
                                                "nameIdentifierScheme",
                                            ]
                                        },
                                    },
                                },
                            },
                        },
                        "titles": {
                            "type": "array",
                            "minItems": 1,
                            "items": {"type": "object", "required": ["title"]},
                        },
                        "publisher": {"type": "string", "minLength": 1},
                        "publicationYear": {"type": "integer", "minimum": 1000},
                        "types": {
                            "type": "object",
                            "required": ["resourceTypeGeneral"],
                            "properties": {"resourceTypeGeneral": {"const": "Dataset"}},
                        },
                        "dates": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["date", "dateType"],
                                "properties": {
                                    "date": {
                                        "type": "string",
                                        "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
                                    },
                                    "dateType": {
                                        "enum": [
                                            "Accepted",
                                            "Available",
                                            "Copyrighted",
                                            "Collected",
                                            "Coverage",
                                            "Created",
                                            "Issued",
                                            "Submitted",
                                            "Updated",
                                            "Valid",
                                            "Withdrawn",
                                            "Other",
                                        ]  # fmt: skip
                                    },
                                },
                            },
                        },
                        "relatedIdentifiers": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": [
                                    "relatedIdentifier",
                                    "relatedIdentifierType",
                                    "relationType",
                                ],  # fmt: skip
                                "properties": {
                                    "relatedIdentifierType": {"enum": IDENTIFIER_TYPES},
                                    "relationType": {"enum": RELATION_TYPES},
                                },
                            },
                        },
                    },
                },
            },
        }
    },
}


def _links(header: str) -> list[dict]:
    """A Link header (RFC 8288) as its links: url, rel and type."""
    links = []
    for part in header.split(", <"):
        url, _, params = part.lstrip("<").partition(">")
        link = {"url": url}
        for param in params.split(";"):
            name, _, value = param.strip().partition("=")
            if name:
                link[name] = value.strip('"')
        links.append(link)
    return links


@pytest.fixture
def versions(test_app, clean_database, make_user, make_dataset):
    """Two published versions of a lineage, with its concept DOI, and an
    article the first one supplements."""
    user = make_user()
    first = make_dataset(
        user,
        doi="10.1234/v1",
        title="Pizza",
        publication_doi="https://doi.org/10.1016/j.jss.2024.112150",
        dataset_concept_doi="10.1234/concept",
    )
    first.published_at = datetime(2025, 5, 4, 10, 0)
    second = make_dataset(
        user,
        doi="10.1234/v2",
        title="Pizza",
        origin=first,
        dataset_concept_doi="10.1234/concept",
    )
    second.published_at = datetime(2026, 1, 2, 9, 0)
    db.session.commit()
    return first, second


def test_the_record_has_the_real_dates_and_the_version(versions):
    first, second = versions
    record = record_of(second, BASE)

    assert (record.version, str(record.issued), str(record.created)) == (
        "2",
        "2026-01-02",
        str(second.created_at.date()),
    )
    assert record.landing == f"{BASE}/doi/10.1234/v2/"
    assert record.cite_as == "https://doi.org/10.1234/v2"
    assert [p.name for p in record.creators] == ["Ada Lovelace"]


def test_a_version_names_its_concept_and_its_neighbours(versions):
    first, second = versions

    one = {(r.relation, r.identifier) for r in record_of(first, BASE).related}
    two = {(r.relation, r.identifier) for r in record_of(second, BASE).related}

    assert ("IsVersionOf", "10.1234/concept") in one and (
        "IsVersionOf",
        "10.1234/concept",
    ) in two
    assert ("IsPreviousVersionOf", "10.1234/v2") in one
    assert ("IsNewVersionOf", "10.1234/v1") in two
    assert ("IsSupplementTo", "10.1016/j.jss.2024.112150") in one


def test_an_article_that_cannot_be_read_is_not_named(
    test_app, clean_database, make_user, make_dataset
):
    dataset = make_dataset(make_user(), publication_doi="see the paper")

    assert not [
        r for r in record_of(dataset, BASE).related if r.relation == "IsSupplementTo"
    ]


def test_an_anonymous_dataset_names_nobody(
    test_app, clean_database, make_user, make_dataset
):
    dataset = make_dataset(make_user())
    dataset.visibility = "anonymous"
    db.session.commit()

    record = record_of(dataset, BASE)

    assert record.creators == () and record.anonymous
    assert metadata.datacite(record)["data"]["attributes"]["creators"] == [
        {"name": "Anonymous", "nameType": "Organizational"}
    ]


def test_the_datacite_record_keeps_datacites_rules(versions):
    jsonschema = pytest.importorskip("jsonschema")
    first, second = versions

    for dataset in versions:
        record = metadata.datacite(record_of(dataset, BASE))
        jsonschema.validate(record, DATACITE_SCHEMA)
    attributes = metadata.datacite(record_of(second, BASE))["data"]["attributes"]
    assert {"date": "2026-01-02", "dateType": "Issued"} in attributes["dates"]
    assert attributes["version"] == "2" and attributes["publicationYear"] == 2026


def test_the_rdf_reads_back_the_same_in_turtle_and_in_rdf_xml(versions):
    first, second = versions
    record = record_of(second, BASE)

    from_turtle = Graph().parse(data=metadata.turtle(record), format="turtle")
    from_xml = Graph().parse(data=metadata.rdf_xml(record), format="xml")

    assert len(from_turtle) == len(from_xml) == len(metadata.graph(record))
    subject = URIRef("https://doi.org/10.1234/v2")
    assert (
        subject,
        DCTERMS.replaces,
        URIRef("https://doi.org/10.1234/v1"),
    ) in from_turtle
    assert (
        subject,
        DCTERMS.isVersionOf,
        URIRef("https://doi.org/10.1234/concept"),
    ) in from_xml


def test_rdf_escapes_a_title_with_quotes_and_lines(
    test_app, clean_database, make_user, make_dataset
):
    dataset = make_dataset(make_user(), title='The "best" pizza\n<script>')

    turtle = metadata.turtle(record_of(dataset, BASE))
    title = next(
        Graph().parse(data=turtle, format="turtle").objects(predicate=DCTERMS.title)
    )

    assert str(title) == 'The "best" pizza\n<script>'


def test_the_json_ld_says_the_version_and_its_neighbours(versions):
    first, second = versions
    document = metadata.json_ld(record_of(first, BASE))

    assert document["@id"] == "https://doi.org/10.1234/v1"
    assert document["datePublished"] == "2025-05-04"
    assert document["version"] == "1"
    assert document["dcterms:isReplacedBy"] == {"@id": "https://doi.org/10.1234/v2"}
    assert document["isBasedOn"] == "https://doi.org/10.1016/j.jss.2024.112150"


def test_the_signposting_has_one_cite_as_and_the_version_links(versions):
    first, second = versions
    described_by = [(f"{BASE}/x.json", "application/vnd.datacite.datacite+json")]

    one = _links(metadata.link_header(record_of(first, BASE), described_by))
    two = _links(metadata.link_header(record_of(second, BASE), described_by))

    for links in (one, two):
        cite_as = [link for link in links if link["rel"] == "cite-as"]
        assert len(cite_as) == 1
        assert all(link.get("type") for link in links if link["rel"] == "describedby")
        assert {"https://schema.org/Dataset", "https://schema.org/AboutPage"} <= {
            link["url"] for link in links if link["rel"] == "type"
        }
    rels = {link["rel"]: link["url"] for link in one}
    assert rels["cite-as"] == "https://doi.org/10.1234/v1"
    assert (
        rels["latest-version"] == rels["successor-version"] == f"{BASE}/doi/10.1234/v2/"
    )
    assert "predecessor-version" not in rels
    rels = {link["rel"]: link["url"] for link in two}
    assert rels["predecessor-version"] == f"{BASE}/doi/10.1234/v1/"
    assert "latest-version" not in rels


def test_a_concept_doi_resolves_to_its_newest_public_version(versions):
    first, second = versions

    assert identity.latest_for_concept("10.1234/concept").id == second.id
    second.status = "withdrawn"
    db.session.commit()
    assert identity.latest_for_concept("10.1234/concept").id == first.id
    assert identity.latest_for_concept("10.9999/unknown") is None


def _files(count: int) -> tuple[Distribution, ...]:
    return tuple(
        Distribution(
            name=f"{n}.uvl",
            url=f"{BASE}/doi/10.1234/v1/files/raw/{n}.uvl",
            size=1,
            media_type="text/plain",
        )
        for n in range(count)
    )


def test_the_signposting_lists_the_files_while_a_header_can_hold_them(versions):
    record = record_of(versions[0], BASE)

    few = _links(metadata.link_header(replace(record, distributions=_files(3)), []))

    assert [link["url"] for link in few if link["rel"] == "item"] == [
        d.url for d in _files(3)
    ]


def test_the_signposting_of_many_files_leaves_them_out(versions):
    record = record_of(versions[0], BASE)

    header = metadata.link_header(replace(record, distributions=_files(15000)), [])

    assert len(header) < metadata.MAX_ITEM_LINKS_BYTES
    links = _links(header)
    assert "item" not in {link["rel"] for link in links}
    assert len([link for link in links if link["rel"] == "cite-as"]) == 1
