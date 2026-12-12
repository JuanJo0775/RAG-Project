"""Lo corregido en un espacio sensible nunca sale hacia la IA, aunque luego se quite la marca."""

from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.execute("ALTER TABLE aclaracion ADD sensible boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE aclaracion DROP sensible")
