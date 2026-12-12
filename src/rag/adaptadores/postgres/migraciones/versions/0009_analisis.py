"""Lo que se entiende de cada archivo y lo que cuesta (Entrega 1 del ciclo básico)."""

from alembic import op

revision = "0009"
down_revision = "0008"

SUBIR = (
    # Es cola y resultado. Se borra con su archivo: nada derivado sobrevive (ADR-026).
    """
    CREATE TABLE analisis (
      archivo_id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL,
      clase text NOT NULL,
      nombre text NOT NULL,
      conversacion text NOT NULL,
      duracion real NOT NULL DEFAULT 0,
      estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'en_curso', 'reintentar', 'hecha', 'omitida', 'fallida')),
      descartar boolean NOT NULL DEFAULT false,
      intentos integer NOT NULL DEFAULT 0,
      motivo text,
      no_antes_de timestamptz NOT NULL DEFAULT now(),
      bloqueada_hasta timestamptz,
      resumen text NOT NULL DEFAULT '',
      texto text NOT NULL DEFAULT '',
      llano text NOT NULL DEFAULT '',
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX ON analisis (no_antes_de)"
    " WHERE estado IN ('pendiente', 'en_curso', 'reintentar')",
    "CREATE INDEX ON analisis (espacio_id)",
    "ALTER TABLE archivo ADD descartado_en timestamptz",
    # Sin llave al espacio: el gasto queda aunque el espacio se borre; no guarda contenido.
    """
    CREATE TABLE uso_ia (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      espacio_id uuid NOT NULL,
      modelo text NOT NULL,
      tarea text NOT NULL,
      fichas integer NOT NULL,
      fecha timestamptz NOT NULL DEFAULT now()
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON analisis TO rag_app",
    "GRANT SELECT, INSERT ON uso_ia TO rag_app",
    "ALTER TABLE analisis ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY analisis_del_espacio ON analisis
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE uso_ia ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY uso_ia_del_espacio ON uso_ia
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE analisis, uso_ia")
    op.execute("ALTER TABLE archivo DROP descartado_en")
