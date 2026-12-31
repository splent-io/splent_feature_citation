from __future__ import annotations

from splent_framework.db import db
from splent_framework.repositories.BaseRepository import BaseRepository

from splent_io.splent_feature_citation.models import Reference
from splent_io.splent_feature_dataset.models import DataSet


class ReferenceRepository(BaseRepository):
    def __init__(self):
        super().__init__(Reference)

    def of_key(self, key: str) -> Reference | None:
        return Reference.query.filter_by(key=key).first()

    def in_order(self) -> list[Reference]:
        return Reference.query.order_by(Reference.position, Reference.id).all()

    def any(self) -> bool:
        return db.session.query(Reference.id).first() is not None


class DatasetRepository(BaseRepository):
    """dataset's datasets, as the sitemap needs them."""

    def __init__(self):
        super().__init__(DataSet)

    def listed(self, clause):
        """The query of those ``clause`` keeps, the oldest first."""
        return DataSet.query.filter(clause).order_by(DataSet.id)
