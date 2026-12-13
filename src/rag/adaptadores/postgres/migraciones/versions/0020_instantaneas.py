"""Instantáneas de la base subidas a las nubes (C02 §7, RNF-23)."""

from alembic import op

revision = "0020"
down_revision = "0019"


def upgrade() -> None:
    op.execute(
        "CREATE TABLE instantanea (nombre text NOT NULL, cuenta text NOT NULL,"
        " marca text NOT NULL, creada timestamptz NOT NULL DEFAULT now(),"
        " PRIMARY KEY (nombre, cuenta))"
    )


def downgrade() -> None:
    op.execute("DROP TABLE instantanea")
