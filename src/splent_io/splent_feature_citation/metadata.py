"""The FAIR descriptions of a published dataset, from its Record (CT-1):
schema.org JSON-LD, DataCite JSON, Turtle and RDF/XML, and the signposting
Link header of its landing.

The RDF is a graph rdflib builds and writes, so its Turtle and its RDF/XML
are the same statements, escaped as each syntax asks; dataset's Turtle was
written by hand, and its "application/rdf+xml" answered with Turtle.
"""

from __future__ import annotations

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, RDF, XSD

from splent_io.splent_feature_citation.record import Record

SDO = Namespace("https://schema.org/")
DCMITYPE_DATASET = "http://purl.org/dc/dcmitype/Dataset"


def _orcid_url(raw: str | None) -> str | None:
    if not raw:
        return None
    return raw if raw.startswith("http") else f"https://orcid.org/{raw}"


def _one_or_all(values):
    values = list(values)
    return values[0] if len(values) == 1 else values


def _iso(day):
    return day.isoformat() if day else None


# ── schema.org JSON-LD ───────────────────────────────────────────────────────


def json_ld(record: Record) -> dict:
    def person(p):
        node = {"@type": "Person", "name": p.name}
        given, family = p.parts()
        if given:
            node["givenName"], node["familyName"] = given, family
        if p.affiliation:
            node["affiliation"] = {"@type": "Organization", "name": p.affiliation}
        orcid = _orcid_url(p.orcid)
        if orcid:
            node["@id"] = orcid
            node["identifier"] = {
                "@type": "PropertyValue",
                "propertyID": "ORCID",
                "value": p.orcid,
                "url": orcid,
            }
        return node

    organization = {
        "@type": "Organization",
        "name": record.publisher,
        "url": record.publisher_url,
    }
    identifiers = []
    if record.doi:
        identifiers.append(
            {
                "@type": "PropertyValue",
                "propertyID": "DOI",
                "value": record.doi,
                "url": record.cite_as,
            }
        )
    elif record.pid:
        identifiers.append(
            {
                "@type": "PropertyValue",
                "propertyID": record.pid_scheme,
                "value": record.pid,
                "url": record.landing,
            }
        )
    by_relation = {r.relation: r for r in record.related}
    doc = {
        "@context": {
            "@vocab": "https://schema.org/",
            "dcterms": "http://purl.org/dc/terms/",
        },
        "@type": "Dataset",
        "@id": record.cite_as,
        "url": record.landing,
        "identifier": identifiers,
        "name": record.title,
        "description": record.description,
        "creator": [person(p) for p in record.creators],
        "publisher": organization,
        "provider": organization,
        "includedInDataCatalog": {**organization, "@type": "DataCatalog"},
        "datePublished": _iso(record.issued),
        "dateCreated": _iso(record.created),
        "dateModified": _iso(record.modified),
        "version": record.version,
        "inLanguage": record.language,
        "keywords": list(record.keywords),
        "license": record.license_url,
        "isAccessibleForFree": True,
        "encodingFormat": _one_or_all(record.media_types),
        "conformsTo": _one_or_all(record.specifications),
        "sameAs": [record.record_url] if record.record_url else [],
        "distribution": [
            {
                "@type": "DataDownload",
                "name": d.name,
                "encodingFormat": d.media_type,
                "contentUrl": d.url,
                "contentSize": str(d.size),
            }
            for d in record.distributions
        ],
        "dcterms:type": {"@id": DCMITYPE_DATASET},
        "dcterms:license": {"@id": record.license_url},
    }
    if "IsVersionOf" in by_relation:
        doc["dcterms:isVersionOf"] = {"@id": by_relation["IsVersionOf"].url}
    if "IsNewVersionOf" in by_relation:
        doc["dcterms:replaces"] = {"@id": by_relation["IsNewVersionOf"].url}
    if "IsPreviousVersionOf" in by_relation:
        doc["dcterms:isReplacedBy"] = {"@id": by_relation["IsPreviousVersionOf"].url}
    if "IsSupplementTo" in by_relation:
        doc["isBasedOn"] = by_relation["IsSupplementTo"].url
        doc["citation"] = by_relation["IsSupplementTo"].url
    return {key: value for key, value in doc.items() if value not in (None, [], "")}


# ── DataCite JSON ────────────────────────────────────────────────────────────


def datacite(record: Record) -> dict:
    """The record as DataCite's REST API takes it (metadata schema 4)."""
    creators = []
    for p in record.creators:
        given, family = p.parts()
        creator = {"name": p.name, "nameType": "Personal"}
        if given:
            creator["givenName"], creator["familyName"] = given, family
        if p.affiliation:
            creator["affiliation"] = [{"name": p.affiliation}]
        orcid = _orcid_url(p.orcid)
        if orcid:
            creator["nameIdentifiers"] = [
                {
                    "nameIdentifier": orcid,
                    "nameIdentifierScheme": "ORCID",
                    "schemeUri": "https://orcid.org",
                }
            ]
        creators.append(creator)
    if not creators:
        # DataCite asks for a creator, and an anonymous record names nobody:
        # the same "Anonymous" the deposit at the publisher carries.
        creators = [{"name": "Anonymous", "nameType": "Organizational"}]
    dates = [
        {"date": _iso(day), "dateType": kind}
        for day, kind in (
            (record.issued, "Issued"),
            (record.created, "Created"),
            (record.modified, "Updated"),
        )
        if day
    ]
    attributes = {
        "doi": record.doi,
        "url": record.landing,
        "identifiers": (
            [{"identifier": record.pid, "identifierType": record.pid_scheme}]
            if record.pid and not record.doi
            else []
        ),
        "creators": creators,
        "titles": [{"title": record.title, "lang": record.language}],
        "publisher": record.publisher,
        "publicationYear": record.year,
        "types": {
            "resourceType": "Dataset",
            "resourceTypeGeneral": "Dataset",
            "schemaOrg": "Dataset",
        },
        "subjects": [{"subject": k, "lang": record.language} for k in record.keywords],
        "dates": dates,
        "language": record.language,
        "relatedIdentifiers": [
            {
                "relatedIdentifier": r.identifier,
                "relatedIdentifierType": r.scheme,
                "relationType": r.relation,
            }
            for r in record.related
        ],
        "formats": list(record.media_types),
        "sizes": [f"{sum(d.size for d in record.distributions)} bytes"],
        "version": record.version,
        "rightsList": [
            {
                "rights": record.license_name,
                "rightsUri": record.license_url,
                "rightsIdentifier": record.license_spdx.lower(),
                "rightsIdentifierScheme": "SPDX",
                "schemeUri": "https://spdx.org/licenses/",
            }
        ],
        "descriptions": (
            [
                {
                    "description": record.description,
                    "descriptionType": "Abstract",
                    "lang": record.language,
                }
            ]
            if record.description
            else []
        ),
    }
    attributes = {k: v for k, v in attributes.items() if v not in (None, [], "")}
    return {"data": {"type": "dois", "id": record.doi or "", "attributes": attributes}}


# ── RDF: Turtle and RDF/XML ──────────────────────────────────────────────────


def graph(record: Record) -> Graph:
    g = Graph()
    g.bind("schema", SDO)
    g.bind("dcterms", DCTERMS)
    g.bind("dcat", DCAT)
    subject = URIRef(record.cite_as)
    g.add((subject, RDF.type, SDO.Dataset))
    g.add((subject, RDF.type, DCAT.Dataset))
    g.add((subject, DCTERMS.type, URIRef(DCMITYPE_DATASET)))
    for predicate in (SDO.name, DCTERMS.title):
        g.add((subject, predicate, Literal(record.title, lang=record.language)))
    if record.description:
        for predicate in (SDO.description, DCTERMS.description):
            g.add(
                (subject, predicate, Literal(record.description, lang=record.language))
            )
    g.add((subject, SDO.url, URIRef(record.landing)))
    g.add((subject, DCAT.landingPage, URIRef(record.landing)))
    identifier = record.doi or record.pid
    if identifier:
        g.add((subject, DCTERMS.identifier, Literal(identifier)))
    g.add((subject, SDO.version, Literal(record.version)))
    # DCAT 3's dcat:version, which rdflib's DCAT namespace predates.
    g.add((subject, URIRef(f"{DCAT}version"), Literal(record.version)))
    for day, predicates in (
        (record.issued, (SDO.datePublished, DCTERMS.issued)),
        (record.created, (SDO.dateCreated, DCTERMS.created)),
        (record.modified, (SDO.dateModified, DCTERMS.modified)),
    ):
        if day:
            for predicate in predicates:
                g.add((subject, predicate, Literal(day, datatype=XSD.date)))
    license_ = URIRef(record.license_url)
    g.add((subject, SDO.license, license_))
    g.add((subject, DCTERMS.license, license_))
    g.add((subject, DCTERMS.rights, Literal(record.license_name)))
    publisher = BNode()
    g.add((publisher, RDF.type, SDO.Organization))
    g.add((publisher, SDO.name, Literal(record.publisher)))
    g.add((publisher, SDO.url, URIRef(record.publisher_url)))
    g.add((subject, SDO.publisher, publisher))
    g.add((subject, DCTERMS.publisher, publisher))
    for keyword in record.keywords:
        g.add((subject, SDO.keywords, Literal(keyword)))
        g.add((subject, DCAT.keyword, Literal(keyword)))
    for p in record.creators:
        orcid = _orcid_url(p.orcid)
        author = URIRef(orcid) if orcid else BNode()
        g.add((author, RDF.type, SDO.Person))
        g.add((author, SDO.name, Literal(p.name)))
        g.add((subject, SDO.creator, author))
        g.add((subject, DCTERMS.creator, author))
    for media_type in record.media_types:
        g.add((subject, SDO.encodingFormat, Literal(media_type)))
        g.add((subject, DCTERMS.format, Literal(media_type)))
    for specification in record.specifications:
        g.add((subject, DCTERMS.conformsTo, URIRef(specification)))
    for related in record.related:
        target = URIRef(related.url)
        predicate = {
            "IsVersionOf": DCTERMS.isVersionOf,
            "IsNewVersionOf": DCTERMS.replaces,
            "IsPreviousVersionOf": DCTERMS.isReplacedBy,
            "IsSupplementTo": DCTERMS.isReferencedBy,
            "IsIdenticalTo": SDO.sameAs,
        }.get(related.relation)
        if predicate is not None:
            g.add((subject, predicate, target))
    for d in record.distributions:
        node = URIRef(d.url)
        g.add((subject, DCAT.distribution, node))
        g.add((subject, SDO.distribution, node))
        g.add((node, RDF.type, DCAT.Distribution))
        g.add((node, RDF.type, SDO.DataDownload))
        g.add((node, DCTERMS.title, Literal(d.name)))
        g.add((node, DCAT.downloadURL, node))
        g.add((node, DCAT.mediaType, Literal(d.media_type)))
        g.add((node, DCAT.byteSize, Literal(d.size, datatype=XSD.nonNegativeInteger)))
        if d.conforms_to:
            g.add((node, DCTERMS.conformsTo, URIRef(d.conforms_to)))
    return g


def turtle(record: Record) -> str:
    return graph(record).serialize(format="turtle")


def rdf_xml(record: Record) -> str:
    return graph(record).serialize(format="pretty-xml")


# ── The landing page's head ──────────────────────────────────────────────────


def head_tags(record: Record) -> list[tuple[str, str]]:
    """(name, content) of the <meta> tags of the landing: Highwire Press's
    citation_*, which Google Scholar and Zotero read, and Dublin Core's."""
    pairs = [
        ("citation_title", record.title),
        *(("citation_author", p.name) for p in record.creators),
        (
            "citation_publication_date",
            record.issued.strftime("%Y/%m/%d") if record.issued else None,
        ),
        ("citation_publisher", record.publisher),
        ("citation_doi", record.doi),
        ("citation_language", record.language),
        ("citation_keywords", "; ".join(record.keywords) or None),
        ("DC.title", record.title),
        *(("DC.creator", p.name) for p in record.creators),
        ("DC.description", record.description or None),
        ("DC.publisher", record.publisher),
        ("DC.date", _iso(record.issued)),
        ("DC.type", "Dataset"),
        ("DC.identifier", f"doi:{record.doi}" if record.doi else record.landing),
        ("DC.rights", record.license_name),
        ("DC.language", record.language),
        *(("DC.subject", keyword) for keyword in record.keywords),
        *(("DC.format", media_type) for media_type in record.media_types),
    ]
    return [(name, content) for name, content in pairs if content]


# ── Signposting ──────────────────────────────────────────────────────────────


#: What the item links of a landing's Link header may take. A proxy refuses a
#: response whose headers pass its buffer, nginx's 4 KB by default, with a 502:
#: a dataset of 116 models asked for 12 KB, one of 15,000 for 1.6 MB.
MAX_ITEM_LINKS_BYTES = 1500


def _link(url: str, rel: str, media_type: str | None) -> str:
    return f'<{url}>; rel="{rel}"' + (f'; type="{media_type}"' if media_type else "")


def _item_links(record: Record) -> list[tuple[str, str, str | None]]:
    """A link per file, or none when they do not all fit in a header: part of
    the list would say nothing, and the descriptions name every file."""
    items = [(d.url, "item", d.media_type) for d in record.distributions]
    if sum(len(_link(*item)) + 2 for item in items) > MAX_ITEM_LINKS_BYTES:
        return []
    return items


def link_header(record: Record, described_by: list[tuple[str, str]]) -> str:
    """The signposting Link header of the landing (RFC 8288, FAIR
    signposting level 1, RFC 5829's version relations).

    One cite-as, the record's own DOI: the article a dataset supplements is
    no identity of the dataset's. ``described_by`` is the (url, media type)
    of each description the hub serves.
    """
    links = [(record.cite_as, "cite-as", None)]
    links += [(url, "describedby", media_type) for url, media_type in described_by]
    links += _item_links(record)
    links += [
        (record.license_url, "license", None),
        ("https://schema.org/Dataset", "type", None),
        ("https://schema.org/AboutPage", "type", None),
    ]
    links += [(_orcid_url(p.orcid), "author", None) for p in record.creators if p.orcid]
    for url, relation in (
        (record.latest, "latest-version"),
        (record.previous, "predecessor-version"),
        (record.next, "successor-version"),
    ):
        if url:
            links.append((url, relation, None))
    return ", ".join(_link(url, rel, media_type) for url, rel, media_type in links)
