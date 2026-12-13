"""De qué hablaba cada mensaje del bot y las correcciones guardadas (Entrega 2, parte D)."""

from alembic import op

revision = "0013"
down_revision = "0012"

SUBIR = (
    """
    CREATE TABLE mensaje_ligado (
      espacio_id uuid NOT NULL REFERENCES espacio,
      conversacion text NOT NULL,
      mensaje text NOT NULL,
      elemento_id uuid NOT NULL,
      pregunta_id uuid,
      FOREIGN KEY (espacio_id, elemento_id) REFERENCES elemento (espacio_id, id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX ON mensaje_ligado (espacio_id, conversacion, mensaje)",
    # Lo que la persona aclaró, para no repetir el error (RQF-21).
    """
    CREATE TABLE aclaracion (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      usuario_id uuid NOT NULL,
      texto text NOT NULL,
      creada timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ON aclaracion (espacio_id, creada)",
    "GRANT SELECT, INSERT ON mensaje_ligado, aclaracion TO rag_app",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)
    for tabla in ("mensaje_ligado", "aclaracion"):
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {tabla}_del_espacio ON {tabla}"
            " USING (espacio_id = rag_espacio_actual())"
            " WITH CHECK (espacio_id = rag_espacio_actual())"
        )


def downgrade() -> None:
    op.execute("DROP TABLE mensaje_ligado")
    op.execute("DROP TABLE aclaracion")
