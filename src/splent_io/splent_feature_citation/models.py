"""The hub's own references, what its "Cite us" lists (CT-2).

uvlhub wrote them into a template, each one four times over, as BibTeX,
RIS, APA and text, with a DOI in the BibTeX that was a doi.org address. A
Reference is the work, once, and every format is written from it
(references.py). They are data: a product loads its own (seeders.py, the
``references-load`` command), and a hub of another kind lists others, or
none.
"""

from splent_framework.db import db


class Reference(db.Model):
    __tablename__ = "citation_reference"
    __table_args__ = (db.UniqueConstraint("key", name="uq_citation_reference_key"),)

    id = db.Column(db.Integer, primary_key=True)
    #: Stable, by which a product's file updates it and a link names it.
    key = db.Column(db.String(64), nullable=False)
    #: What the "Cite us" tab of the reference says (UVLHub, UVL).
    label = db.Column(db.String(64), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    #: "article", "dataset" or "software".
    kind = db.Column(db.String(16), nullable=False, default="article")
    title = db.Column(db.String(500), nullable=False)
    #: [{"given": ..., "family": ...} or {"name": ...}], in the credit's order.
    authors = db.Column(db.JSON, nullable=False)
    container = db.Column(db.String(255))
    volume = db.Column(db.String(32))
    issue = db.Column(db.String(32))
    pages = db.Column(db.String(32))
    year = db.Column(db.Integer)
    publisher = db.Column(db.String(255))
    #: Bare, as 10.1016/j.jss.2024.112150.
    doi = db.Column(db.String(255))
    issn = db.Column(db.String(9))
    url = db.Column(db.String(500))
    keywords = db.Column(db.JSON)

    def __repr__(self):
        return f"Reference<{self.key}>"
