"""Interfaz del bot: tandas de avisos, borrador del propósito y copias por espacio."""

from alembic import op

revision = "0005"
down_revision = "0004"

SUBIR = (
    "ALTER TABLE espacio ADD proposito_borrador text, ADD copias smallint CHECK (copias IN (1, 2))",
    """
    CREATE TABLE tanda (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      conversacion text NOT NULL,
      aviso text,
      actualizada timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ON tanda (espacio_id, conversacion, actualizada)",
    # Puede ir vacía: lo recibido antes de las tandas es cada uno su propia tanda.
    "ALTER TABLE tarea ADD tanda_id uuid",
    "CREATE INDEX ON tarea (tanda_id)",
    "GRANT SELECT, INSERT, UPDATE ON tanda TO rag_app",
    "ALTER TABLE tanda ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY tanda_del_espacio ON tanda
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("ALTER TABLE tarea DROP tanda_id")
    op.execute("DROP TABLE tanda")
    op.execute("ALTER TABLE espacio DROP proposito_borrador, DROP copias")
