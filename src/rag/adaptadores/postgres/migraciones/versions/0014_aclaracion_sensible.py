"""Lo escrito en un espacio sensible no sale hacia la IA, aunque luego se quite la marca (DS-10)."""

from alembic import op

revision = "0014"
down_revision = "0013"

SUBIR = (
    # Por prudencia, lo ya guardado cuenta como sensible; lo nuevo dice su valor al insertarse.
    "ALTER TABLE aclaracion ADD sensible boolean NOT NULL DEFAULT true",
    "ALTER TABLE elemento ADD sensible boolean NOT NULL DEFAULT false",
    "UPDATE elemento e SET sensible = true FROM espacio s WHERE s.id = e.espacio_id AND s.sensible",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("ALTER TABLE elemento DROP sensible")
    op.execute("ALTER TABLE aclaracion DROP sensible")
