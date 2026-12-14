"""Lo escrito de un archivo siendo sensible no va a ninguna IA, aunque luego no lo sea (DS-10)."""

from alembic import op

revision = "0029"
down_revision = "0028"


def upgrade() -> None:
    op.execute("ALTER TABLE recepcion ADD COLUMN reservado boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE recepcion DROP COLUMN reservado")
