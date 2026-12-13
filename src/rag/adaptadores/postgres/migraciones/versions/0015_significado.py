"""Vectores de lo analizado, para buscar por significado (entrega 3, ADR-005 y ADR-033)."""

from alembic import op

revision = "0015"
down_revision = "0014"

SUBIR = (
    """
    CREATE TABLE significado (
      espacio_id uuid NOT NULL,
      archivo_id uuid NOT NULL,
      fragmento integer NOT NULL,
      PRIMARY KEY (archivo_id, fragmento),
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX ON significado (espacio_id)",
    "GRANT SELECT, INSERT, DELETE ON significado TO rag_app",
    "ALTER TABLE significado ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY significado_del_espacio ON significado
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    # Sin pgvector (la base local) no hay columna y la búsqueda sigue por palabras.
    """
    DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
        CREATE EXTENSION IF NOT EXISTS vector;
        ALTER TABLE significado ADD vector vector(768);
      END IF;
    END $$
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE significado")
