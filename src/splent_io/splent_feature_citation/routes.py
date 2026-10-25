"""How a dataset is cited and described, its QR code, the hub's own "Cite
us", and the sitemap of the landings.

uvlhub 2.12's addresses for the BibTeX and the QR (/doi/<doi>/bibtex,
/doi/<doi>/qr, /datasets/<id>/qr) are dataset's routes, frozen (CO-1); they
keep answering there until dataset hands them to citation. These are
citation's own:

| Address | What |
|---|---|
| ``/datasets/<id>/cite/<format>`` | The dataset in a format (formats.py), ``?download=1`` as a file |
| ``/datasets/<id>/cite/qr.<png, jpg or svg>`` | Its QR code, cached |
| ``/cite-us`` and ``/cite-us/<key>/<format>`` | The hub's references |
| ``/sitemap/datasets.xml`` | The landing of every public version |

Only a dataset anyone may read, with its identifier, is cited; any other
is not there (404), as dataset's access policy answers. None is under
/doi/<doi>/: a DOI has slashes, so dataset's /doi/<path:doi>/bibtex would
take /doi/<doi>/cite/bibtex for the DOI "<doi>/cite"; a client that knows
the DOI alone asks the landing, by content negotiation, once dataset hands
it over.
"""

from flask import abort, make_response, render_template, request
from markupsafe import escape

from splent_io.splent_feature_citation import citation_bp, formats, identity, qr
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
