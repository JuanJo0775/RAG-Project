"""Qué se pregunta en cada espacio por lo mucho que se corrige (RQF-22, ADR-041)."""

from alembic import op

revision = "0024"
down_revision = "0023"

TIPOS = "'mismo', 'version', 'contradiccion'"

SUBIR = (
    """
    CREATE TABLE politica (
      espacio_id uuid NOT NULL REFERENCES espacio ON DELETE CASCADE,
      tipo text NOT NULL CHECK (tipo IN ('fecha', 'temas')),
      preguntar boolean NOT NULL,
      desde timestamptz,
      PRIMARY KEY (espacio_id, tipo)
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON politica TO rag_app",
    "ALTER TABLE politica ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY politica_del_espacio ON politica
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE pregunta DROP CONSTRAINT pregunta_tipo_check",
    "ALTER TABLE pregunta ADD CONSTRAINT pregunta_tipo_check"
    f" CHECK (tipo IN ({TIPOS}, 'fecha', 'temas'))",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE politica")
    op.execute("DELETE FROM pregunta WHERE tipo IN ('fecha', 'temas')")
    op.execute("ALTER TABLE pregunta DROP CONSTRAINT pregunta_tipo_check")
    op.execute(f"ALTER TABLE pregunta ADD CONSTRAINT pregunta_tipo_check CHECK (tipo IN ({TIPOS}))")
