from splent_io.splent_feature_citation.repositories import CitationRepository
from splent_framework.services.BaseService import BaseService


class CitationService(BaseService):
    def __init__(self):
        super().__init__(CitationRepository())
