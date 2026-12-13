"""Lo escrito en un espacio sensible no sale hacia la IA, aunque luego se quite la marca (DS-10)."""

from alembic import op

revision = "0014"
down_revision = "0013"

SUBIR = (
    # Por prudencia, lo ya guardado cuenta como sensible; lo nuevo dice su valor al insertarse.
    "ALTER TABLE aclaracion ADD sensible boolean NOT NULL DEFAULT true",
    "ALTER TABLE elemento ADD sensible boolean NOT NULL DEFAULT true",
    "ALTER TABLE elemento ALTER sensible SET DEFAULT false",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("ALTER TABLE elemento DROP sensible")
    op.execute("ALTER TABLE aclaracion DROP sensible")
