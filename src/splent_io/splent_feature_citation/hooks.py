"""Template hooks for splent_feature_citation.

- dataset.view.head: the FAIR metadata of a published dataset's page, its
  JSON-LD, the links its descriptions are at (describedby) and the meta
  tags reference managers read (dataset 0.13.0 draws the slot);
- dataset.view.actions: the "Cite" of a published dataset, among the
  actions of its page;
- dataset.view.scripts: the dialog it opens, which fetches the dataset in
  the format a reader picks (formats.py), with its QR code, and the script;
- home.aside: "Cite us!", the hub's own references, when it has some and
  CITATION_HOME_CARD holds.
"""

from flask import render_template

from splent_framework.hooks.template_hooks import register_template_hook
from splent_framework.params import param


def landing_head(dataset):
    from flask import url_for

    from splent_io.splent_feature_citation import formats, metadata
    from splent_io.splent_feature_citation.identity import is_citable
    from splent_io.splent_feature_citation.record import record_of

    if not is_citable(dataset):
        return ""
    record = record_of(dataset)
    return render_template(
        "hooks/citation_dataset_head.html",
        record=record,
        described_by=[
            (
                url_for(
                    "citation.cite_dataset",
                    dataset_id=dataset.id,
                    fmt=f.key,
                    _external=True,
                ),
                f.media_type,
            )
            for f in formats.descriptions()
        ],
        meta_tags=metadata.head_tags(record),
        json_ld=metadata.json_ld(record),
    )


def cite_button(dataset):
    from splent_io.splent_feature_citation.identity import is_citable

    if not is_citable(dataset):
        return ""
    return render_template("hooks/citation_dataset_button.html", dataset=dataset)


def cite_dialog(dataset):
    from splent_io.splent_feature_citation import formats
    from splent_io.splent_feature_citation.identity import is_citable

    if not is_citable(dataset):
        return ""
    from splent_io.splent_feature_citation.identity import cite_as

    return render_template(
        "hooks/citation_dataset_dialog.html",
        dataset=dataset,
        citation_formats=formats.citations(),
        cite_as=cite_as,
    )


def home_card():
    from flask import url_for

    from splent_io.splent_feature_citation import formats, references

    if not param("citation", "CITATION_HOME_CARD"):
        return ""
    listed = references.listed()
    if not listed:
        return ""
    return render_template(
        "hooks/citation_home_card.html",
        references=listed,
        works=references.work_of,
        citation_formats=formats.citations(),
        sources=[
            (
                reference.label,
                url_for("citation.cite_reference", key=reference.key, fmt="__FORMAT__"),
            )
            for reference in listed
        ],
    )


register_template_hook("dataset.view.head", landing_head, order=10)
register_template_hook("dataset.view.primary_actions", cite_button, order=30)
register_template_hook("dataset.view.scripts", cite_dialog, order=120)
register_template_hook("home.aside", home_card, order=900)
