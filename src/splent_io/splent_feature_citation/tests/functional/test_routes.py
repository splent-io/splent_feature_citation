"""citation's addresses: a dataset in each format, its QR code with its
cache (CT-3), the hub's "Cite us" (CT-2), the sitemap of the landings, and
what citation adds to the dataset page and the home."""

from unittest.mock import patch

import pytest

from splent_io.splent_feature_citation import formats, qr


def _published(test_client, make_user, make_dataset, **kwargs):
    with test_client.application.app_context():
        return make_dataset(make_user(), **kwargs).id


@pytest.mark.parametrize(
    "fmt, media_type",
    [
        ("bibtex", "application/x-bibtex"),
        ("ris", "application/x-research-info-systems"),
        ("apa", "text/plain"),
        ("text", "text/plain"),
        ("csl", "application/vnd.citationstyles.csl+json"),
        ("datacite", "application/vnd.datacite.datacite+json"),
        ("jsonld", "application/ld+json"),
        ("turtle", "text/turtle"),
        ("rdfxml", "application/rdf+xml"),
    ],
)
def test_a_dataset_in_each_format(
    test_client, make_user, make_dataset, fmt, media_type
):
    dataset_id = _published(test_client, make_user, make_dataset)

    response = test_client.get(f"/datasets/{dataset_id}/cite/{fmt}")

    assert response.status_code == 200
    assert response.mimetype == media_type
    assert "10.1234/test1" in response.get_data(as_text=True)
    if formats.get_format(fmt).describes:
        assert response.headers["Link"].endswith(
            '/doi/10.1234/test1/>; rel="describes"'
        )


def test_a_download_is_a_file_named_after_the_entry(
    test_client, make_user, make_dataset
):
    dataset_id = _published(test_client, make_user, make_dataset, title="Pizza models")

    response = test_client.get(f"/datasets/{dataset_id}/cite/bibtex?download=1")

    assert response.headers["Content-Disposition"].startswith("attachment;")
    assert 'filename="lovelace' in response.headers["Content-Disposition"]
    assert response.headers["Content-Disposition"].endswith('.bib"')


def test_only_a_published_dataset_is_cited(test_client, make_user, make_dataset):
    draft_id = _published(test_client, make_user, make_dataset, doi=None)

    assert test_client.get(f"/datasets/{draft_id}/cite/bibtex").status_code == 404
    assert test_client.get(f"/datasets/{draft_id}/cite/qr.png").status_code == 404
    assert test_client.get("/datasets/999999/cite/bibtex").status_code == 404


def test_an_unknown_format_is_not_there(test_client, make_user, make_dataset):
    dataset_id = _published(test_client, make_user, make_dataset)

    assert test_client.get(f"/datasets/{dataset_id}/cite/endnote").status_code == 404


# ── The QR code (CT-3, CT-4) ─────────────────────────────────────────────────


@pytest.fixture
def fresh_qr():
    from splent_framework.cache import clear_memory

    clear_memory()
    return qr


def test_the_qr_carries_the_doi_and_is_drawn_once(
    test_client, make_user, make_dataset, fresh_qr
):
    dataset_id = _published(test_client, make_user, make_dataset)
    url = f"/datasets/{dataset_id}/cite/qr.png"

    with patch.object(qr, "draw", wraps=qr.draw) as drawn:
        first = test_client.get(url)
        again = test_client.get(url)

    assert first.status_code == again.status_code == 200
    assert first.mimetype == "image/png" and first.data[:4] == b"\x89PNG"
    assert first.data == again.data
    drawn.assert_called_once()
    assert drawn.call_args.args[0] == "https://doi.org/10.1234/test1"
    assert first.headers["Cache-Control"] == "public, max-age=86400"


def test_a_browser_that_has_the_qr_gets_a_304(
    test_client, make_user, make_dataset, fresh_qr
):
    dataset_id = _published(test_client, make_user, make_dataset)
    url = f"/datasets/{dataset_id}/cite/qr.svg"
    etag = test_client.get(url).headers["ETag"]

    with patch.object(qr, "draw") as drawn:
        response = test_client.get(url, headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.headers["ETag"] == etag
    drawn.assert_not_called()


def test_each_format_of_the_qr(test_client, make_user, make_dataset, fresh_qr):
    dataset_id = _published(test_client, make_user, make_dataset)

    svg = test_client.get(f"/datasets/{dataset_id}/cite/qr.svg")
    jpg = test_client.get(f"/datasets/{dataset_id}/cite/qr.jpeg?download=1")

    assert svg.mimetype == "image/svg+xml" and b"<svg" in svg.data
    assert jpg.mimetype == "image/jpeg"
    assert (
        jpg.headers["Content-Disposition"]
        == f'attachment; filename="dataset_{dataset_id}_qr.jpg"'
    )


# ── Cite us (CT-2) ───────────────────────────────────────────────────────────


@pytest.fixture
def hub_references(test_client):
    from conftest import REFERENCES  # noqa: E402 - the tests' own data

    from splent_io.splent_feature_citation import references

    with test_client.application.app_context():
        references.load(REFERENCES)
    return test_client


def test_the_hub_says_whether_it_lists_references(test_client):
    # UXA-44: with no reference of its own the page says there are none, so
    # the shells draw no button that leads there.
    from conftest import REFERENCES  # noqa: E402 - the tests' own data

    from splent_io.splent_feature_citation import references

    with test_client.application.app_context():
        assert references.any_listed() is False
        references.load(REFERENCES)
        assert references.any_listed() is True


def test_cite_us_lists_the_references_and_writes_each_format(hub_references):
    page = hub_references.get("/cite-us").get_data(as_text=True)

    assert "UVLHub: A feature model data repository" in page
    assert page.index("UVLHub:") < page.index("UVL: Feature modelling")
    assert 'data-citation-source="/cite-us/uvlhub/__FORMAT__"' in page

    bibtex = hub_references.get("/cite-us/uvlhub/bibtex").get_data(as_text=True)
    assert "doi = {10.1016/j.jss.2024.112150}" in bibtex
    assert "author = {Romero-Organvidez, David and Galindo, José A." in bibtex
    ris = hub_references.get("/cite-us/uvl/ris").get_data(as_text=True)
    assert "SN  - 0164-1212" in ris and "VL  - 225" in ris
    apa = hub_references.get("/cite-us/uvlhub/apa").get_data(as_text=True)
    assert apa.startswith(
        "Romero-Organvidez, D., Galindo, J. A., Sundermann, C., Horcas, J.-M., & Benavides, D. (2024)."
    )
    assert hub_references.get("/cite-us/uvlhub/datacite").status_code == 404
    assert hub_references.get("/cite-us/nobody/bibtex").status_code == 404


def test_loading_again_updates_by_key(hub_references):
    from conftest import REFERENCES  # noqa: E402 - the tests' own data

    from splent_io.splent_feature_citation import references

    with hub_references.application.app_context():
        changed = [dict(REFERENCES[1], title="UVL, revised"), REFERENCES[0]]
        references.load(changed)
        assert [(r.key, r.title) for r in references.listed()] == [
            ("uvl", "UVL, revised"),
            ("uvlhub", REFERENCES[0]["title"]),
        ]


def test_the_references_load_from_the_products_file(test_client, tmp_path, monkeypatch):
    from click.testing import CliRunner

    from splent_io.splent_feature_citation import references
    from splent_io.splent_feature_citation.commands import references_load
    from splent_io.splent_feature_citation.seeders import ReferenceSeeder

    path = tmp_path / "references.toml"
    path.write_text(
        '[[reference]]\nkey = "hub"\nlabel = "Hub"\ntitle = "A hub"\n'
        'authors = ["Doe, Jane"]\nyear = 2026\ndoi = "doi:10.5281/zenodo.42"\n'
    )
    app = test_client.application
    monkeypatch.setitem(app.config, "CITATION_REFERENCES_FILE", str(path))

    with app.app_context():
        ReferenceSeeder().run()
        assert [(r.key, r.doi) for r in references.listed()] == [
            ("hub", "10.5281/zenodo.42")
        ]
        path.write_text(
            '[[reference]]\nkey = "hub"\ntitle = "T"\nauthors = ["A, B"]\nissn = "1"\n'
        )
        refused = CliRunner().invoke(references_load, [])
        assert refused.exit_code != 0 and "ISSN" in refused.output
        assert references.listed()[0].title == "A hub"


# ── The dataset page and the home ────────────────────────────────────────────


def test_the_dataset_page_offers_to_cite_it(test_client, make_user, make_dataset):
    _published(test_client, make_user, make_dataset)

    body = test_client.get("/doi/10.1234/test1/").get_data(as_text=True)

    assert 'data-bs-target="#citationDatasetModal"' in body
    assert 'id="citationDatasetModal"' in body
    assert 'data-citation-format="ris"' in body
    assert "/citation/js/citation.js" in body
    assert test_client.get("/citation/js/citation.js").status_code == 200


def test_the_qr_is_named_by_the_identifier_it_carries(
    test_client, make_user, make_dataset
):
    """The text that stands for the QR says where it leads, the DOI's
    address at doi.org; an identifier of the hub's own whose provider names
    no landing here keeps its plain name, ID."""
    from splent_framework.db import db

    from splent_io.splent_feature_dataset.models import DatasetStatus

    with test_client.application.app_context():
        user = make_user()
        make_dataset(user)
        local = make_dataset(user, doi=None, title="Local dataset")
        local.pid, local.pid_scheme = local.public_id, "local"
        local.status = DatasetStatus.PUBLISHED.value
        db.session.commit()
        public_id = local.public_id

    with_doi = test_client.get("/doi/10.1234/test1/").get_data(as_text=True)
    with_id = test_client.get(f"/records/{public_id}/").get_data(as_text=True)

    assert 'alt="QR code that leads to https://doi.org/10.1234/test1"' in with_doi
    assert 'alt="QR code of the ID"' in with_id


def test_the_home_card_names_the_references(hub_references, test_app):
    from splent_io.splent_feature_citation.hooks import home_card

    with test_app.test_request_context("/"):
        card = home_card()

    assert "Cite us!" in card and "ISSN 0164-1212" in card
    assert "https://doi.org/10.1016/j.jss.2024.112150" in card
    assert 'id="citationHubModal"' in card


def test_no_card_without_references_or_when_the_product_turns_it_off(
    hub_references, test_app, monkeypatch
):
    from splent_io.splent_feature_citation.hooks import home_card

    monkeypatch.setitem(test_app.config, "CITATION_HOME_CARD", False)
    with test_app.test_request_context("/"):
        assert home_card() == ""


# ── The sitemap ──────────────────────────────────────────────────────────────


def test_the_sitemap_lists_every_public_landing(test_client, make_user, make_dataset):
    with test_client.application.app_context():
        user = make_user()
        make_dataset(user, doi="10.1234/a")
        make_dataset(user, doi=None, title="Draft")

    response = test_client.get("/sitemap/datasets.xml")

    assert response.mimetype == "application/xml"
    body = response.get_data(as_text=True)
    assert "<loc>http://localhost/doi/10.1234/a/</loc>" in body
    assert body.count("<url>") == 1
