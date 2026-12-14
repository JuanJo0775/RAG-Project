"""El tope por archivo pasa de 50 a 200 MB (ADR-053).

Hasta ahora nadie podía pasar de 20 MB, así que los 50 guardados eran el valor inicial y no una
decisión de nadie.
"""

from alembic import op

revision = "0028"
down_revision = "0027"


def _cambiar(de: int, a: int) -> None:
    op.execute(f"ALTER TABLE espacio ALTER tamano_max SET DEFAULT {a}")
    for tabla in ("espacio", "usuario"):  # constantes de este archivo, no datos
        op.execute(f"UPDATE {tabla} SET tamano_max = {a} WHERE tamano_max = {de}")  # noqa: S608


def upgrade() -> None:
    _cambiar(52428800, 209715200)


def downgrade() -> None:
    _cambiar(209715200, 52428800)
