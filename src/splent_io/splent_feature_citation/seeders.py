import logging

from splent_framework.seeders.BaseSeeder import BaseSeeder

from splent_io.splent_feature_citation import references

logger = logging.getLogger(__name__)


class ReferenceSeeder(BaseSeeder):
    """The hub's own references, from the file CITATION_REFERENCES_FILE
    names (references.py). A product that names none seeds none."""

    def run(self):
        path = references.product_file()
        if path is None:
            return
        stored = references.load(references.read_file(path))
        logger.info("Seeded %s references from %s", len(stored), path)
