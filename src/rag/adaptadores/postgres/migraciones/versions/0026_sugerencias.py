"""Lo que propone un chat de IA hasta que la persona contesta (ADR-045)."""

from alembic import op

revision = "0026"
down_revision = "0025"

SUBIR = (
    """
    CREATE TABLE sugerencia (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio ON DELETE CASCADE,
      usuario_id uuid NOT NULL REFERENCES usuario,
      tipo text NOT NULL CHECK (tipo IN ('titulo', 'fecha', 'borrar', 'tema')),
      objetivo uuid NOT NULL,
      valor text NOT NULL,
      estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'hecha', 'rechazada')),
      creada timestamptz NOT NULL DEFAULT now()
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON sugerencia TO rag_app",
    "ALTER TABLE sugerencia ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY sugerencia_del_espacio ON sugerencia
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE sugerencia")
