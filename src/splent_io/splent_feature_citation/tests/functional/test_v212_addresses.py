"""The 2.12 addresses of the BibTeX and the QR (CO-1), served here once
dataset hands them over (dataset 0.13.0), the limit on the costly answers
(CT-3), and what the landing asks of this feature: its content negotiation
and the FAIR metadata of its page."""

from unittest.mock import patch

import pytest
from werkzeug.datastructures import MIMEAccept

from splent_io.splent_feature_citation import formats, qr, throttle

V212_ENDPOINTS = {
    "export_bibtex_by_doi",
    "export_bibtex",
    "export_bibtex_content",
    "dataset_qr_by_doi",
    "dataset_qr_by_id",
}


@pytest.fixture
def handed_over(test_client):
    """The app's dataset has handed 2.12's addresses to this feature."""
    if "citation.export_bibtex_by_doi" not in test_client.application.view_functions:
        pytest.skip("this dataset (0.12.0 or older) still serves 2.12's addresses")
    return test_client


@pytest.fixture
def fresh_qr():
    from splent_framework.cache import clear_memory

    clear_memory()
    return qr


def _published(test_client, make_user, make_dataset, **kwargs):
    with test_client.application.app_context():
        return make_dataset(make_user(), **kwargs).id


def test_every_address_is_served_once_and_here(handed_over):
    rules = [
        rule
        for rule in handed_over.application.url_map.iter_rules()
        if rule.endpoint.partition(".")[2] in V212_ENDPOINTS
    ]

    assert {rule.endpoint for rule in rules} == {
        f"citation.{view}" for view in V212_ENDPOINTS
    }
    assert len(rules) == 8
    assert all(rule.methods >= {"GET"} for rule in rules)


def test_the_bibtex_by_doi_and_by_id_is_a_file_named_as_212_named_it(
    handed_over, make_user, make_dataset
):
    dataset_id = _published(
        handed_over, make_user, make_dataset, title="Models_of 100% cars"
    )

    for url in (
        "/doi/10.1234/test1/bibtex",
        "/doi/10.1234/test1/bibtex/",
        f"/datasets/export-bibtex/{dataset_id}",
    ):
        response = handed_over.get(url)
        assert response.status_code == 200, url
        assert response.mimetype == "application/x-bibtex"
        assert response.headers["Content-Disposition"] == (
            f'attachment; filename="{dataset_id}_bibtex.bib"'
        )
        body = response.get_data(as_text=True)
        # Escaped as LaTeX reads it (CT-1).
        assert r"Models\_of 100\% cars" in body
        assert "doi = {10.1234/test1}" in body

    content = handed_over.get(f"/datasets/export-bibtex-content/{dataset_id}")
    assert content.get_json()["filename"] == f"{dataset_id}_bibtex.bib"
    assert content.get_json()["content"].startswith("@dataset{")


def test_a_draft_has_no_bibtex_and_no_qr(handed_over, make_user, make_dataset, login):
    draft_id = _published(handed_over, make_user, make_dataset, doi=None)

    # Nobody else is told it exists; its owner gets 2.12's 400.
    assert handed_over.get(f"/datasets/export-bibtex/{draft_id}").status_code == 404
    assert handed_over.get(f"/datasets/{draft_id}/qr").status_code == 404
    login()
    assert handed_over.get(f"/datasets/export-bibtex/{draft_id}").status_code == 400
    assert handed_over.get("/doi/10.9999/none/bibtex").status_code == 404


def test_a_withdrawn_doi_answers_its_tombstone_status(
    handed_over, make_user, make_dataset
):
    from splent_framework.db import db

    with handed_over.application.app_context():
        dataset = make_dataset(make_user())
        dataset.status = "withdrawn"
        dataset.withdrawal_reason = "copyright"
        db.session.commit()

    assert handed_over.get("/doi/10.1234/test1/bibtex").status_code == 451
    assert handed_over.get("/doi/10.1234/test1/qr").status_code == 451


def test_the_qr_of_212_is_cached_with_its_etag(
    handed_over, make_user, make_dataset, fresh_qr
):
    dataset_id = _published(handed_over, make_user, make_dataset)

    with patch.object(qr, "draw", wraps=qr.draw) as drawn:
        by_id = handed_over.get(f"/datasets/{dataset_id}/qr")
        by_doi = handed_over.get("/doi/10.1234/test1/qr/")
        svg = handed_over.get(f"/datasets/{dataset_id}/qr/?format=svg&download=1")
        again = handed_over.get(
            "/doi/10.1234/test1/qr", headers={"If-None-Match": by_id.headers["ETag"]}
        )

    assert by_id.mimetype == "image/png" and by_id.data == by_doi.data
    assert by_id.headers["Cache-Control"] == "public, max-age=86400"
    assert svg.mimetype == "image/svg+xml"
    assert svg.headers["Content-Disposition"] == (
        f'attachment; filename="dataset_{dataset_id}_qr.svg"'
    )
    assert again.status_code == 304
    # Once a PNG and once an SVG: the rest came from the cache.
    assert drawn.call_count == 2
    assert drawn.call_args_list[0].args[0] == "https://doi.org/10.1234/test1"


def test_citation_takes_them_only_from_a_dataset_that_lets_go(monkeypatch):
    import splent_io.splent_feature_dataset as dataset

    from splent_io.splent_feature_citation import takes_v212_addresses

    monkeypatch.setattr(dataset, "serves_citation_routes", lambda: True, raising=False)
    assert takes_v212_addresses() is False
    monkeypatch.setattr(dataset, "serves_citation_routes", lambda: False)
    assert takes_v212_addresses() is True
    monkeypatch.delattr(dataset, "serves_citation_routes")
    assert takes_v212_addresses() is False


# ── The limit on the costly answers (CT-3) ───────────────────────────────────


@pytest.fixture
def two_a_minute(test_client, monkeypatch):
    monkeypatch.setitem(test_client.application.config, "CITATION_COSTLY_PER_MINUTE", 2)
    throttle.reset()
    yield
    throttle.reset()


def _from(address):
    return {"environ_base": {"REMOTE_ADDR": address}}


def test_an_address_past_its_rdf_of_the_minute_waits(
    test_client, make_user, make_dataset, two_a_minute
):
    dataset_id = _published(test_client, make_user, make_dataset)
    url = f"/datasets/{dataset_id}/cite/turtle"

    answers = [test_client.get(url, **_from("10.0.0.7")).status_code for _ in range(3)]
    other = test_client.get(url, **_from("10.0.0.8"))
    cheap = test_client.get(f"/datasets/{dataset_id}/cite/bibtex", **_from("10.0.0.7"))

    assert answers == [200, 200, 429]
    assert other.status_code == 200
    assert cheap.status_code == 200
    refused = test_client.get(url, **_from("10.0.0.7"))
    assert 0 < int(refused.headers["Retry-After"]) <= 60
    assert refused.get_json()["code"] == "rate_limited"


def test_only_a_qr_drawn_is_counted(
    test_client, make_user, make_dataset, two_a_minute, fresh_qr
):
    dataset_id = _published(test_client, make_user, make_dataset)
    address = _from("10.0.0.9")

    cached = [
        test_client.get(f"/datasets/{dataset_id}/cite/qr.png", **address).status_code
        for _ in range(5)
    ]
    svg = test_client.get(f"/datasets/{dataset_id}/cite/qr.svg", **address)
    jpg = test_client.get(f"/datasets/{dataset_id}/cite/qr.jpg", **address)

    assert cached == [200] * 5
    assert svg.status_code == 200
    assert jpg.status_code == 429


# ── What the landing asks ────────────────────────────────────────────────────


def test_the_turtle_of_212_is_still_negotiated():
    accept = MIMEAccept([("application/x-turtle", 1)])

    assert formats.negotiate(accept).key == "turtle"
    assert formats.negotiate(MIMEAccept([("text/html", 1)])) is None


def test_the_head_of_the_landing_says_its_fair_metadata(
    test_client, make_user, make_dataset
):
    from splent_framework.db import db
    from splent_io.splent_feature_dataset.models import DataSet

    from splent_io.splent_feature_citation.hooks import landing_head

    dataset_id = _published(
        test_client, make_user, make_dataset, title="Cars </script><b>x</b>"
    )
    with test_client.application.test_request_context("/"):
        html = landing_head(db.session.get(DataSet, dataset_id))

    assert f'/datasets/{dataset_id}/cite/jsonld">' in html
    assert 'rel="describedby" type="text/turtle"' in html
    assert '<meta name="citation_doi" content="10.1234/test1">' in html
    assert '<meta name="citation_author" content="Ada Lovelace">' in html
    assert '<meta name="citation_publisher" content="' in html
    script = html.split('<script type="application/ld+json">')[1].split("</script>")[0]
    assert "\\u003c/script\\u003e" in script


def test_the_record_says_the_words_of_the_description(
    test_client, make_user, make_dataset
):
    from splent_framework.db import db
    from splent_io.splent_feature_dataset.models import DataSet

    from splent_io.splent_feature_citation.record import record_of

    with test_client.application.app_context():
        dataset = make_dataset(make_user(), description="Some **models**\n\n- one")
        if not hasattr(dataset.ds_meta_data, "description_format"):
            pytest.skip("this dataset (0.12.0 or older) stores HTML only")
        dataset.ds_meta_data.description_format = "markdown"
        db.session.commit()
        with test_client.application.test_request_context("/"):
            record = record_of(db.session.get(DataSet, dataset.id))

    assert record.description == "Some models one"
    assert "<strong>models</strong>" in record.description_html


def test_answers_asked_for_at_once_do_not_pass_the_limit(
    test_client, make_user, make_dataset, two_a_minute, monkeypatch
):
    """Every request saw room before any of them counted."""
    from splent_framework.ratelimit import SharedThrottle

    url = f"/datasets/{_published(test_client, make_user, make_dataset)}/cite/turtle"
    monkeypatch.setattr(SharedThrottle, "retry_after", lambda *a, **kw: 0)

    answers = [test_client.get(url, **_from("10.0.0.7")).status_code for _ in range(4)]

    assert answers == [200, 200, 429, 429]
