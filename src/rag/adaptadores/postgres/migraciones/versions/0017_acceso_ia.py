"""Claves y tokens de los chats externos: solo su huella (entrega 5, RQF-37)."""

from alembic import op

revision = "0017"
down_revision = "0016"

SUBIR = (
    """
    CREATE TABLE acceso_ia (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio (id),
      usuario_id uuid NOT NULL REFERENCES usuario (id),
      clase text NOT NULL CHECK (clase IN ('clave', 'codigo', 'acceso', 'renovacion')),
      huella text NOT NULL UNIQUE,
      datos jsonb NOT NULL DEFAULT '{}',
      vence timestamptz,
      creado timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ON acceso_ia (espacio_id, usuario_id)",
    "GRANT SELECT, INSERT, DELETE ON acceso_ia TO rag_app",
    "ALTER TABLE acceso_ia ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY acceso_ia_del_espacio ON acceso_ia
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE acceso_ia")
