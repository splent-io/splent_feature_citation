"""The hub's own references, its "Cite us" (CT-2)

Revision ID: citation0001_references
Revises:
Create Date: 2026-10-25 12:00:00
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "citation0001_references"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("citation_reference"):
        return
    op.create_table(
        "citation_reference",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("label", sa.String(64), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("authors", sa.JSON(), nullable=False),
        sa.Column("container", sa.String(255), nullable=True),
        sa.Column("volume", sa.String(32), nullable=True),
        sa.Column("issue", sa.String(32), nullable=True),
        sa.Column("pages", sa.String(32), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("publisher", sa.String(255), nullable=True),
        sa.Column("doi", sa.String(255), nullable=True),
        sa.Column("issn", sa.String(9), nullable=True),
        sa.Column("url", sa.String(500), nullable=True),
        sa.Column("keywords", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_citation_reference_key"),
    )


def downgrade():
    if sa.inspect(op.get_bind()).has_table("citation_reference"):
        op.drop_table("citation_reference")
