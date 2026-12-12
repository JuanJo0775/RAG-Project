"""Afirmaciones que pueden cambiar, versiones y sus preguntas (Entrega 2, parte C)."""

from alembic import op

revision = "0012"
down_revision = "0011"

SUBIR = (
    # Lo que un documento afirma y puede dejar de ser cierto (AC-10).
    """
    CREATE TABLE afirmacion (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL,
      elemento_id uuid NOT NULL,
      asunto text NOT NULL,
      atributo text NOT NULL
        CHECK (atributo IN ('fecha', 'plazo', 'decision', 'estado', 'valor')),
      valor text NOT NULL,
      origen text NOT NULL CHECK (origen IN ('usuario', 'documento', 'inferido')),
      vigencia text NOT NULL DEFAULT 'vigente'
        CHECK (vigencia IN ('vigente', 'sustituida', 'en_contradiccion', 'descartada')),
      frente_a uuid,  -- la que la sustituyó o la contradice
      contexto_id uuid,
      creada timestamptz NOT NULL DEFAULT now(),
      FOREIGN KEY (espacio_id, elemento_id) REFERENCES elemento (espacio_id, id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX ON afirmacion (espacio_id, elemento_id)",
    "GRANT SELECT, INSERT, UPDATE ON afirmacion TO rag_app",
    "ALTER TABLE afirmacion ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY afirmacion_del_espacio ON afirmacion
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE pregunta ALTER entidad_id DROP NOT NULL,"
    " ADD tipo text NOT NULL DEFAULT 'mismo'"
    " CHECK (tipo IN ('mismo', 'version', 'contradiccion')),"
    " ADD antes text NOT NULL DEFAULT '', ADD asunto text NOT NULL DEFAULT '',"
    " ADD objetivo uuid, ADD nuevo uuid",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DELETE FROM pregunta WHERE tipo <> 'mismo'")
    op.execute(
        "ALTER TABLE pregunta DROP tipo, DROP antes, DROP asunto, DROP objetivo, DROP nuevo,"
        " ALTER entidad_id SET NOT NULL"
    )
    op.execute("DROP TABLE afirmacion")
