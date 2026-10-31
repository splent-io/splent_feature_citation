"""splent_feature_citation: how a hub's datasets are cited and described.

The formats a dataset is cited in (BibTeX, RIS, APA, text, CSL-JSON) and
described in (DataCite, JSON-LD, Turtle, RDF/XML), from one record of it
(record.py), with real dates and the relations of its versions (CT-1); its
QR code, cached (CT-3); its identity, one landing and its DOI to cite it as
(CT-4); and the hub's own references, its "Cite us", as data (CT-2).

The service CitationService is what dataset asks for these, and uvlhub
2.12's addresses of the BibTeX and the QR are served here once dataset hands
them over (README, "Taking over from dataset").
"""

import importlib

from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_citation.services import CitationService

citation_bp = create_blueprint(__name__)

#: Says to dataset that this feature serves uvlhub 2.12's addresses of the
#: BibTeX and the QR (routes.V212) once it lets go of them: dataset 0.13.0's
#: serves_citation_routes reads it.
TAKES_V212_ADDRESSES = True


def takes_v212_addresses() -> bool:
    """Whether this feature serves uvlhub 2.12's addresses of the BibTeX and
    the QR: when dataset no longer does (0.13.0 and later, asked through its
    serves_citation_routes). An older dataset serves them itself."""
    dataset = importlib.import_module("splent_io.splent_feature_dataset")
    serves_them = getattr(dataset, "serves_citation_routes", None)
    return serves_them is not None and not serves_them()


def init_feature(app):
    register_service(app, "CitationService", CitationService)
    # Whether the hub has references to show under "Cite us!", for the
    # shells to draw the button only then.
    from splent_io.splent_feature_citation.references import any_listed

    app.add_template_global(any_listed, name="citation_has_references")
    # The landings, in the site's sitemap and at /sitemap/datasets.xml.
    from splent_framework.sitemap import register_sitemap

    from splent_io.splent_feature_citation.routes import sitemap_entries

    register_sitemap(app, "datasets", sitemap_entries)


def inject_context_vars(app):
    return {}
