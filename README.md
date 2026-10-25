# splent_feature_citation

The `citation` feature of a [SPLENT](https://splent.io) product line: how a
hub's datasets are cited and described, their QR codes, their identity, and
the hub's own "Cite us".

A SPLENT feature is a Python package that a product composes with others:
its models, routes, services, templates and hooks are registered when the
product starts. What this feature provides and requires is listed in the
`[tool.splent.contract]` section of `pyproject.toml`, which
`splent feature:contract --write` keeps in sync with the source.

## Use it in a product

```bash
splent feature:add splent_feature_citation
```

It requires dataset 0.8.0 or later.

## One record, every format (CT-1)

A published dataset is described once, as a record (`record.py`), and every
format writes that record (`formats.py`):

| Key | What | Media type |
|-----|------|------------|
| `bibtex` | BibTeX | application/x-bibtex |
| `ris` | RIS | application/x-research-info-systems |
| `apa` | APA 7 | text/plain |
| `text` | How to cite it in a sentence | text/plain |
| `csl` | CSL-JSON | application/vnd.citationstyles.csl+json |
| `datacite` | DataCite JSON | application/vnd.datacite.datacite+json |
| `jsonld` | schema.org JSON-LD | application/ld+json |
| `turtle` | RDF, Turtle | text/turtle |
| `rdfxml` | RDF, RDF/XML | application/rdf+xml |

- The dates are real: issued is when the version was published
  (`published_at`), created and modified when its draft was made and last
  changed.
- A version names its concept DOI (IsVersionOf), the version before it
  (IsNewVersionOf) and after it (IsPreviousVersionOf), in DataCite, and
  `dcterms:isVersionOf`, `replaces` and `isReplacedBy` in the RDF and the
  JSON-LD.
- The article a dataset supplements is named only when a DOI or an http
  address can be read in its field (dataset's `article_identifier`).
- BibTeX escapes what LaTeX would run (`& % $ # _ { } ~ ^ \`), writes a name
  as "Family, Given" when its parts are known, braces the title so a style
  keeps its case, and the DOI bare.
- The RDF is a graph rdflib writes, so the Turtle and the RDF/XML are the
  same statements. What a file is comes from dataset's registry of formats,
  which uvl fills for the UVL model.
- The signposting of the landing (`metadata.link_header`) has one cite-as,
  the version's DOI, a describedby per description, an item per file, and
  RFC 5829's latest-version, predecessor-version and successor-version.

`/datasets/<id>/cite/<format>` answers a published dataset in a format,
`?download=1` as a file. A draft, a withdrawn dataset and one nobody may
read are not there (404). A feature adds a format with `register_format`.

## The QR code (CT-3, CT-4)

`/datasets/<id>/cite/qr.<png, jpg or svg>` is the dataset's QR code. It
carries its DOI's doi.org address, which resolves wherever the hub moves.
It is drawn once per address, format and logo, and cached in
splent_feature_redis's cache when the product has it, else in the process.
Its ETag is that key, so a browser that has it gets a 304 without the image
being looked up, and it may keep it `CITATION_QR_CACHE_SECONDS`. The logo
in its middle is `CITATION_QR_LOGO`, else dataset's `DATASET_QR_LOGO`.

The routes that cost the most to answer (the QR codes, the RDF) have no
limit of their own: nginx's `limit_req` is where a hub limits them.

## Identity (CT-4)

`identity.py` says what a dataset is: its one landing, `/doi/<doi>/` with
the slash, the form the QR codes and the citations carry; what it is cited
as, its DOI's address; and where it stands among the public versions of
its lineage. `latest_for_concept(doi)` is the newest public version of the
lineage of a concept DOI, what `/doi/<concept DOI>` should answer 302 to.
`/sitemap/datasets.xml` lists the landing of every public version.

## Cite us (CT-2)

The hub's own references are data (`models.py`, the table
`citation_reference`), and every citing format writes them, with the DOI
bare and the ISSN checked. A product keeps them in a TOML file and names it
in `CITATION_REFERENCES_FILE`, a path from its package; the seeder and
`splent feature:citation references-load [FILE]` load it, updating each by
its key, all of a file or none:

```toml
[[reference]]
key = "uvlhub"
label = "UVLHub"
title = "UVLHub: A feature model data repository using UVL and Open Science principles"
authors = ["Romero-Organvidez, David", "Galindo, José A."]
container = "Journal of Systems and Software"
pages = "112150"
year = 2024
issn = "0164-1212"
doi = "10.1016/j.jss.2024.112150"
```

`/cite-us` lists them, `/cite-us/<key>/<format>` gives one in a format, and
the home page's "Cite us!" card (`home.aside`, `CITATION_HOME_CARD`) names
them, with a dialog that fetches the format a reader picks.

## What it adds to other pages

- The "Cite" of a published dataset, among the actions of its page
  (`dataset.view.actions`), and its dialog, which fetches the format a
  reader picks, with the QR code (`dataset.view.scripts`).
- The "Cite us!" card of the home page (`home.aside`).

## Taking over from dataset

dataset 0.8.0 still answers uvlhub 2.12's addresses itself, with its own
BibTeX, QR and FAIR metadata (`fair_metadata.py`). They are frozen (CO-1),
so the routes stay dataset's and their insides come here, through the
service this feature registers, `CitationService`, when the product has it:

| dataset's | What it asks citation |
|-----------|-----------------------|
| `/doi/<doi>/bibtex`, `/datasets/export-bibtex/<id>`, `-content` | `response(dataset, "bibtex", download=True)`, `bibtex(dataset)` |
| `/doi/<doi>/qr`, `/datasets/<id>/qr` | `qr_response(dataset, fmt, download)` |
| The landing's content negotiation | `negotiate(request.accept_mimetypes)`, then `response(dataset, fmt.key)` |
| The landing's `Link` | `link_header(dataset)` |
| The landing's `rel=canonical` | `canonical_landing(dataset)` |
| The tombstone's citation | `citation_text(dataset)` |
| `/doi/<concept DOI>` | `latest_for_concept(doi)`, a 302 to its landing |

## Develop

```bash
splent feature:test splent_feature_citation
splent feature:contract splent_feature_citation
```

## Release

```bash
splent feature:release splent_feature_citation --dry-run --bump minor
splent feature:release splent_feature_citation
```

The first command rehearses the release and changes nothing. The second
publishes it.
