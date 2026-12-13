"""Cada archivo que trae un ZIP, contenido en él (RQF-12, ADR-040)."""

from alembic import op

revision = "0023"
down_revision = "0022"

SUBIR = (
    """
    CREATE TABLE contenido (
      espacio_id uuid NOT NULL,
      archivo_id uuid NOT NULL,
      posicion integer NOT NULL,
      nombre text NOT NULL,
      texto text NOT NULL DEFAULT '',
      PRIMARY KEY (archivo_id, posicion),
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX ON contenido (espacio_id)",
    "GRANT SELECT, INSERT, UPDATE ON contenido TO rag_app",
    "ALTER TABLE contenido ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY contenido_del_espacio ON contenido
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE contenido")
