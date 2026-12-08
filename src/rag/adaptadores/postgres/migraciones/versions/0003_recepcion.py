"""Recepción: mensajes, tareas, invitaciones e intentos de desconocidos."""

from alembic import op

revision = "0003"
down_revision = "0002"

SUBIR = (
    """
    CREATE TABLE recepcion (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      usuario_id uuid NOT NULL REFERENCES usuario,
      canal text NOT NULL,
      conversacion text NOT NULL,
      mensaje text NOT NULL,
      texto text NOT NULL,
      fecha timestamptz NOT NULL,
      registrado_en timestamptz NOT NULL DEFAULT now(),
      -- Con la fecha: otro bot vuelve a numerar sus mensajes desde el principio.
      UNIQUE (canal, conversacion, mensaje, fecha),
      UNIQUE (espacio_id, id)
    )
    """,
    """
    CREATE TABLE tarea (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL,
      recepcion_id uuid NOT NULL,
      adjunto jsonb NOT NULL,
      estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'en_curso', 'reintentar', 'hecha')),
      intentos integer NOT NULL DEFAULT 0,
      error text,
      no_antes_de timestamptz NOT NULL DEFAULT now(),
      bloqueada_hasta timestamptz,
      archivo_id uuid,
      FOREIGN KEY (espacio_id, recepcion_id) REFERENCES recepcion (espacio_id, id),
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id)
    )
    """,
    "CREATE INDEX ON tarea (no_antes_de) WHERE estado <> 'hecha'",
    """
    CREATE TABLE invitacion (
      huella text PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      vence timestamptz NOT NULL,
      usada_en timestamptz
    )
    """,
    # Del sistema: de un desconocido solo se guarda identificador, fecha y fallos (C07 §5).
    """
    CREATE TABLE intento (
      canal text NOT NULL,
      id_en_canal text NOT NULL,
      ultimo timestamptz NOT NULL,
      fallos integer NOT NULL DEFAULT 0,
      bloqueado_hasta timestamptz,
      PRIMARY KEY (canal, id_en_canal)
    )
    """,
    "GRANT SELECT, INSERT, UPDATE ON recepcion, tarea, invitacion TO rag_app",
    "ALTER TABLE recepcion ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY recepcion_del_espacio ON recepcion
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE tarea ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY tarea_del_espacio ON tarea
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE invitacion ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY invitacion_del_espacio ON invitacion
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE tarea, recepcion, invitacion, intento")
