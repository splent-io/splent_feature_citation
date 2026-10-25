"""CitationService: what dataset asks of citation once it hands its BibTeX,
QR codes, descriptions and signposting over."""

from flask import request

from splent_io.splent_feature_citation.services import CitationService


def test_what_dataset_asks_for(test_client, make_user, make_dataset):
    with test_client.application.app_context():
        dataset_id = make_dataset(make_user()).id

    with test_client.application.test_request_context(
        "/doi/10.1234/test1/", headers={"Accept": "text/turtle"}
    ):
        from splent_framework.db import db
        from splent_io.splent_feature_dataset.models import DataSet

        dataset = db.session.get(DataSet, dataset_id)
        service = CitationService()

        assert service.bibtex(dataset).startswith("@dataset{")
        assert service.citation_text(dataset).endswith("https://doi.org/10.1234/test1")
        assert service.negotiate(request.accept_mimetypes).key == "turtle"
        assert (
            service.canonical_landing(dataset) == "http://localhost/doi/10.1234/test1/"
        )
        link = service.link_header(dataset)
        assert link.count('rel="cite-as"') == 1
        assert '/datasets/%d/cite/datacite>; rel="describedby"' % dataset.id in link
        response = service.response(dataset, "ris", download=True)
        assert response.headers["Content-Disposition"].startswith("attachment;")
        assert service.qr_response(dataset, "svg").mimetype == "image/svg+xml"
