"""Configuración cifrada de las cuentas del almacén."""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    # Del sistema: sin acceso para rag_app y con el contenido cifrado (RNF-27).
    op.execute(
        "CREATE TABLE credencial (nombre text PRIMARY KEY, contenido bytea NOT NULL,"
        " semilla text NOT NULL, actualizada_en timestamptz NOT NULL DEFAULT now())"
    )


def downgrade() -> None:
    op.execute("DROP TABLE credencial")
