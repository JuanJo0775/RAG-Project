"""Almacén: archivos y copias por espacio, y el uso de cada cuenta."""

from alembic import op

revision = "0002"
down_revision = "0001"

SUBIR = (
    """
    CREATE TABLE archivo (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      huella text NOT NULL,
      tamano bigint NOT NULL,
      clave bytea NOT NULL,
      conservado boolean NOT NULL DEFAULT false,
      creado_en timestamptz NOT NULL DEFAULT now(),
      UNIQUE (espacio_id, huella),
      UNIQUE (espacio_id, id)
    )
    """,
    """
    CREATE TABLE copia (
      espacio_id uuid NOT NULL,
      archivo_id uuid NOT NULL,
      cuenta text NOT NULL,
      objeto text NOT NULL,
      huella_cifrada text NOT NULL,
      tamano bigint NOT NULL,
      verificada_en timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (archivo_id, cuenta),
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id)
    )
    """,
    # Del sistema, sin contenido: cuánto ocupa cada cuenta entre todos los espacios (DA-08).
    "CREATE TABLE uso_de_cuenta (cuenta text PRIMARY KEY, usado bigint NOT NULL)",
    "GRANT SELECT, INSERT, UPDATE ON archivo, uso_de_cuenta TO rag_app",
    "GRANT SELECT, INSERT ON copia TO rag_app",
    "ALTER TABLE archivo ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY archivo_del_espacio ON archivo
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE copia ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY copia_del_espacio ON copia
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE copia, archivo, uso_de_cuenta")
