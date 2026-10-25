"""splent_feature_citation: how a hub's datasets are cited and described.

The formats a dataset is cited in (BibTeX, RIS, APA, text, CSL-JSON) and
described in (DataCite, JSON-LD, Turtle, RDF/XML), from one record of it
(record.py), with real dates and the relations of its versions (CT-1); its
QR code, cached (CT-3); its identity, one landing and its DOI to cite it as
(CT-4); and the hub's own references, its "Cite us", as data (CT-2).

The service CitationService is what dataset asks for these when it hands
them over (README, "Taking over from dataset").
"""

from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_citation.services import CitationService

citation_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "CitationService", CitationService)


def inject_context_vars(app):
    return {}
