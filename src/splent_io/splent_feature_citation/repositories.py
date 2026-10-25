from splent_io.splent_feature_citation.models import Citation
from splent_framework.repositories.BaseRepository import BaseRepository


class CitationRepository(BaseRepository):
    def __init__(self):
        super().__init__(Citation)
