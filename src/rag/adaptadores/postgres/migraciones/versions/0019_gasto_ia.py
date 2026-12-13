"""Gasto de IA por mes, para el tope y sus avisos (DO-07)."""

from alembic import op

revision = "0019"
down_revision = "0018"

SUBIR = (
    "CREATE TABLE gasto_ia (mes text PRIMARY KEY, microdolares bigint NOT NULL,"
    " avisado integer NOT NULL DEFAULT 0)",
    "GRANT SELECT, INSERT, UPDATE ON gasto_ia TO rag_app",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE gasto_ia")
