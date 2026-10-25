"""How a dataset is cited and described, its QR code, the hub's own "Cite
us", the sitemap of the landings, and uvlhub 2.12's addresses of the BibTeX
and the QR.

These are citation's own:

| Address | What |
|---|---|
| ``/datasets/<id>/cite/<format>`` | The dataset in a format (formats.py), ``?download=1`` as a file |
| ``/datasets/<id>/cite/qr.<png, jpg or svg>`` | Its QR code, cached |
| ``/cite-us`` and ``/cite-us/<key>/<format>`` | The hub's references |
| ``/sitemap/datasets.xml`` | The landing of every public version |

Only a dataset anyone may read, with its identifier, is cited; any other
is not there (404), as dataset's access policy answers. None is under
/doi/<doi>/: a DOI has slashes, so /doi/<path:doi>/bibtex would take
/doi/<doi>/cite/bibtex for the DOI "<doi>/cite"; a client that knows the
DOI alone asks the landing, by content negotiation.

uvlhub 2.12's addresses, frozen (CO-1), were dataset's up to 0.12.0. They
are served here, with their methods and their endpoints' view names (V212,
``citation.<view>``), once dataset hands them over (dataset 0.13.0 and
later, ``takes_v212_addresses``); with an older dataset they are dataset's,
and none is registered here, so no rule is answered twice:

| Address | What |
|---|---|
| ``/doi/<doi>/bibtex`` and ``/datasets/export-bibtex/<id>`` | The BibTeX, as a file named ``<id>_bibtex.bib`` |
| ``/datasets/export-bibtex-content/<id>`` | The same as ``{content, filename}`` |
| ``/doi/<doi>/qr`` and ``/datasets/<id>/qr`` | The QR code, ``?format=png, jpg or svg``, ``?download=1`` |

Each also answers with the slash after it, as 2.12 did. A withdrawn
dataset's DOI answers 410 (451 for a legal reason) at the first and the
QR, as dataset's lookup by DOI says.
"""

from flask import abort, make_response, render_template, request
from markupsafe import escape

from splent_io.splent_feature_citation import (
    citation_bp,
    formats,
    identity,
    qr,
    throttle,
)
from splent_io.splent_feature_citation import references as hub_references
from splent_io.splent_feature_citation.record import record_of
from splent_io.splent_feature_citation.works import citation_key


def _dataset_or_404(dataset_id):
    from splent_framework.services.service_locator import service_proxy

    dataset = service_proxy("DataSetService").get_or_404(dataset_id)
    if not identity.is_citable(dataset):
        abort(404)
    return dataset


def _text(body: str, fmt, filename: str):
    resp = make_response(body)
    resp.headers["Content-Type"] = fmt.content_type
    disposition = (
        "attachment"
        if request.args.get("download") in {"1", "true", "yes"}
        else "inline"
    )
    resp.headers["Content-Disposition"] = (
        f'{disposition}; filename="{filename}.{fmt.extension}"'
    )
    return resp


def _cited(dataset, key: str):
    fmt = formats.get_format(key)
    if fmt is None:
        abort(404)
    if fmt.costly:
        try:
            throttle.spend()
        except throttle.TooMany as error:
            return throttle.refused(error)
    record = record_of(dataset)
    resp = _text(fmt.render(record), fmt, citation_key(record.work()))
    if fmt.describes:
        resp.headers["Link"] = f'<{record.landing}>; rel="describes"'
    return resp


@citation_bp.route("/datasets/<int:dataset_id>/cite/<fmt>", methods=["GET"])
def cite_dataset(dataset_id, fmt):
    return _cited(_dataset_or_404(dataset_id), fmt)


@citation_bp.route("/datasets/<int:dataset_id>/cite/qr.<ext>", methods=["GET"])
def dataset_qr(dataset_id, ext):
    dataset = _dataset_or_404(dataset_id)
    download = request.args.get("download") in {"1", "true", "yes"}
    return qr.response(
        identity.cite_as(dataset), ext.lower(), download, f"dataset_{dataset.id}_qr"
    )


# ── uvlhub 2.12's addresses (CO-1) ───────────────────────────────────────────


def _access():
    from splent_framework.services.service_locator import service_proxy

    return service_proxy("DatasetAccessPolicy")


def _readable(dataset_id):
    from splent_framework.services.service_locator import service_proxy

    return _access().readable_or_404(
        service_proxy("DataSetService").get_or_404(dataset_id)
    )


def _published(dataset, status=404, description=None):
    """``dataset``, one the caller may read (dataset's access policy has
    said so) that has its identifier, as these addresses always answered;
    else the status 2.12 answered for it. An administrator reads a withdrawn
    dataset's by its id, as dataset served it."""
    if not dataset.is_synchronized():
        abort(status, description=description)
    return dataset


BIBTEX_NEEDS_PUBLISHED = "BibTeX export requires a published dataset."


def _bibtex_file(dataset):
    from splent_io.splent_feature_citation.services import CitationService

    return CitationService().response(
        dataset, "bibtex", download=True, filename=f"{dataset.id}_bibtex"
    )


def export_bibtex_by_doi(doi):
    return _bibtex_file(_published(_access().by_doi_or_abort(doi)))


def export_bibtex(dataset_id):
    return _bibtex_file(_published(_readable(dataset_id), 400, BIBTEX_NEEDS_PUBLISHED))


def export_bibtex_content(dataset_id):
    """The BibTeX as JSON, for the dialog that shows it."""
    from splent_io.splent_feature_citation.services import CitationService

    dataset = _published(_readable(dataset_id), 400, BIBTEX_NEEDS_PUBLISHED)
    return {
        "content": CitationService().bibtex(dataset),
        "filename": f"{dataset.id}_bibtex.bib",
    }


def _v212_qr(dataset):
    _published(dataset, description="QR available only for published datasets.")
    fmt = (request.args.get("format") or "png").lower()
    download = request.args.get("download") in {"1", "true", "yes"}
    return qr.response(
        identity.cite_as(dataset), fmt, download, f"dataset_{dataset.id}_qr"
    )


def dataset_qr_by_doi(doi):
    return _v212_qr(_access().by_doi_or_abort(doi))


def dataset_qr_by_id(dataset_id):
    return _v212_qr(_readable(dataset_id))


#: The rules of 2.12's addresses, as dataset served them up to 0.12.0.
V212 = (
    ("/doi/<path:doi>/bibtex", export_bibtex_by_doi),
    ("/doi/<path:doi>/bibtex/", export_bibtex_by_doi),
    ("/datasets/export-bibtex/<int:dataset_id>", export_bibtex),
    ("/datasets/export-bibtex-content/<int:dataset_id>", export_bibtex_content),
    ("/doi/<path:doi>/qr", dataset_qr_by_doi),
    ("/doi/<path:doi>/qr/", dataset_qr_by_doi),
    ("/datasets/<int:dataset_id>/qr", dataset_qr_by_id),
    ("/datasets/<int:dataset_id>/qr/", dataset_qr_by_id),
)


def serve_v212_addresses(state) -> None:
    """V212 on citation_bp as an app registers it (``state`` is Flask's
    BlueprintSetupState), when dataset has handed them over."""
    from splent_io.splent_feature_citation import takes_v212_addresses

    if not takes_v212_addresses():
        return
    for rule, view in V212:
        state.add_url_rule(rule, view_func=view, methods=["GET"])


citation_bp.record(serve_v212_addresses)


# ── Cite us ──────────────────────────────────────────────────────────────────


@citation_bp.route("/cite-us", methods=["GET"])
def cite_us():
    return render_template(
        "citation/cite_us.html",
        references=hub_references.listed(),
        citation_formats=formats.citations(),
        works=hub_references.work_of,
    )


@citation_bp.route("/cite-us/<key>/<fmt>", methods=["GET"])
def cite_reference(key, fmt):
    from splent_io.splent_feature_citation.models import Reference

    reference = Reference.query.filter_by(key=key).first_or_404()
    chosen = formats.get_format(fmt)
    if chosen is None or chosen.work is None:
        abort(404)
    return _text(chosen.work(hub_references.work_of(reference)), chosen, reference.key)


# ── Sitemap ──────────────────────────────────────────────────────────────────


@citation_bp.route("/sitemap/datasets.xml", methods=["GET"])
def sitemap():
    """The landing of every version anyone may read, for the crawlers that
    index the hub (CT-4)."""
    from splent_io.splent_feature_dataset.access import DatasetAccessPolicy
    from splent_io.splent_feature_dataset.models import DataSet

    entries = []
    for dataset in DataSet.query.filter(DatasetAccessPolicy.public_clause()).order_by(
        DataSet.id
    ):
        landing = identity.landing_url(dataset)
        if not landing:
            continue
        changed = getattr(dataset, "updated_at", None) or dataset.created_at
        entries.append(
            f"<url><loc>{escape(landing)}</loc>"
            + (f"<lastmod>{changed.date().isoformat()}</lastmod>" if changed else "")
            + "</url>"
        )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(entries)
        + "</urlset>\n"
    )
    resp = make_response(body)
    resp.headers["Content-Type"] = "application/xml; charset=utf-8"
    return resp
