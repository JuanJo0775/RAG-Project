"""Los informes encargados y lo que se entregó (entrega 4, C06 §8)."""

from alembic import op

revision = "0016"
down_revision = "0015"

SUBIR = (
    """
    CREATE TABLE resultado (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio (id),
      usuario_id uuid NOT NULL REFERENCES usuario (id),
      conversacion text NOT NULL,
      pedido text NOT NULL,
      archivos uuid[] NOT NULL,
      estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'hecho', 'fallido')),
      intentos integer NOT NULL DEFAULT 0,
      no_antes_de timestamptz NOT NULL DEFAULT now(),
      titulo text NOT NULL DEFAULT '',
      modelo text NOT NULL DEFAULT '',
      citados uuid[] NOT NULL DEFAULT '{}',
      contenido jsonb,
      creado timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ON resultado (espacio_id)",
    "CREATE INDEX ON resultado (no_antes_de) WHERE estado = 'pendiente'",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON resultado TO rag_app",
    "ALTER TABLE resultado ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY resultado_del_espacio ON resultado
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE resultado")
