"""Widen catalog text columns for real Scryfall values.

Revision ID: 003_widen_catalog_text_columns
Revises: 002_adopt_schema_branch
Create Date: 2026-11-28

The schema branch sized artist names and keyword words by inspection of a small
sample. Real Scryfall artist names reach 23 characters (for example
"Antonio José Manzanedo") and keyword actions reach 24 ("Venture into the
dungeon"), which the catalog importer refuses to truncate. This revision widens
both columns so the committed Scryfall snapshot can load without data loss.
"""

import sqlalchemy as sa
from alembic import op

revision = "003_widen_catalog_text_columns"
down_revision = "002_adopt_schema_branch"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "artist",
        "artist",
        existing_type=sa.String(length=16),
        type_=sa.String(length=64),
        existing_nullable=False,
    )
    op.alter_column(
        "keyword",
        "word",
        existing_type=sa.String(length=20),
        type_=sa.String(length=30),
        existing_nullable=False,
    )


def downgrade():
    # Refuse only when widened data is present; otherwise restoring the
    # original widths keeps the downgrade usable for empty catalogs.
    conn = op.get_bind()
    too_long = conn.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM artist WHERE length(artist) > 16) "
            "OR EXISTS (SELECT 1 FROM keyword WHERE length(word) > 20) AS blocked"
        )
    ).scalar_one()
    if too_long:
        raise RuntimeError(
            "Catalog rows exceed the original column widths; remove them before downgrading."
        )
    op.alter_column(
        "keyword",
        "word",
        existing_type=sa.String(length=30),
        type_=sa.String(length=20),
        existing_nullable=False,
    )
    op.alter_column(
        "artist",
        "artist",
        existing_type=sa.String(length=64),
        type_=sa.String(length=16),
        existing_nullable=False,
    )
