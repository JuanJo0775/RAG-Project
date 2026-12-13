"""Preguntas sobre lo organizado y lo necesario para deshacer (Entrega 2, parte B)."""

from alembic import op

revision = "0011"
down_revision = "0010"

SUBIR = (
    # De qué envío salió cada cosa: es lo que se puede deshacer (RQF-23).
    "ALTER TABLE elemento ADD contexto_id uuid",
    "ALTER TABLE relacion ADD contexto_id uuid",
    "ALTER TABLE contexto DROP CONSTRAINT contexto_estado_check",
    "ALTER TABLE contexto ADD CONSTRAINT contexto_estado_check CHECK (estado IN"
    " ('pendiente', 'en_curso', 'reintentar', 'hecha', 'fallida', 'deshecha'))",
    """
    CREATE TABLE pregunta (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      contexto_id uuid NOT NULL,
      conversacion text NOT NULL,
      dicho text NOT NULL,
      llano text NOT NULL,
      entidad_id uuid NOT NULL,
      elementos uuid[] NOT NULL,
      estado text NOT NULL DEFAULT 'abierta'
        CHECK (estado IN ('abierta', 'si', 'no', 'descartada')),
      recordada boolean NOT NULL DEFAULT false,
      creada timestamptz NOT NULL DEFAULT now()
    )
    """,
    # La misma duda no se abre dos veces (AC-19).
    "CREATE UNIQUE INDEX ON pregunta (espacio_id, llano, entidad_id) WHERE estado = 'abierta'",
    "CREATE INDEX ON pregunta (creada) WHERE estado = 'abierta' AND NOT recordada",
    "GRANT SELECT, INSERT, UPDATE ON pregunta TO rag_app",
    "ALTER TABLE pregunta ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY pregunta_del_espacio ON pregunta
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE pregunta")
    op.execute("ALTER TABLE elemento DROP contexto_id")
    op.execute("ALTER TABLE relacion DROP contexto_id")
    op.execute("UPDATE contexto SET estado = 'hecha' WHERE estado = 'deshecha'")
    op.execute("ALTER TABLE contexto DROP CONSTRAINT contexto_estado_check")
    op.execute(
        "ALTER TABLE contexto ADD CONSTRAINT contexto_estado_check CHECK (estado IN"
        " ('pendiente', 'en_curso', 'reintentar', 'hecha', 'fallida'))"
    )
