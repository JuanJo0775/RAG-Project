"""Depurar originales conservando su texto y su organización (AC-15, RQF-46)."""

from alembic import op

revision = "0018"
down_revision = "0017"

SUBIR = (
    "ALTER TABLE archivo ADD COLUMN depurar_pedido timestamptz,"
    " ADD COLUMN depurar_pedido_por uuid, ADD COLUMN depurado_en timestamptz",
    "CREATE INDEX ON archivo (depurar_pedido) WHERE depurar_pedido IS NOT NULL",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute(
        "ALTER TABLE archivo DROP COLUMN depurar_pedido, DROP COLUMN depurar_pedido_por,"
        " DROP COLUMN depurado_en"
    )
