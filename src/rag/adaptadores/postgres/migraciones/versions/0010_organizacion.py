"""Elementos, dimensiones, entidades, relaciones y contextos (Entrega 2 del ciclo básico)."""

from alembic import op

revision = "0010"
down_revision = "0009"

TABLAS = ("contexto", "elemento", "version", "dimension", "entidad", "relacion")

SUBIR = (
    # Lo que una persona manda seguido a un espacio: es el lote y la cola de organizar (AC-14).
    """
    CREATE TABLE contexto (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      usuario_id uuid NOT NULL REFERENCES usuario,
      conversacion text NOT NULL,
      abierto timestamptz NOT NULL DEFAULT now(),
      ultimo timestamptz NOT NULL DEFAULT now(),
      cerrado timestamptz,
      estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'en_curso', 'reintentar', 'hecha', 'fallida')),
      intentos integer NOT NULL DEFAULT 0,
      motivo text,
      no_antes_de timestamptz NOT NULL DEFAULT now(),
      bloqueada_hasta timestamptz,
      UNIQUE (espacio_id, id)
    )
    """,
    "CREATE INDEX ON contexto (no_antes_de)"
    " WHERE estado IN ('pendiente', 'en_curso', 'reintentar')",
    "CREATE INDEX ON contexto (espacio_id, conversacion)",
    "ALTER TABLE recepcion ADD contexto_id uuid,"
    " ADD FOREIGN KEY (espacio_id, contexto_id) REFERENCES contexto (espacio_id, id)",
    "CREATE INDEX ON recepcion (contexto_id)",
    # Lo que la persona reconoce y pide por nombre (C01). Sus fechas son del acontecimiento.
    """
    CREATE TABLE elemento (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      titulo text NOT NULL,
      titulo_origen text NOT NULL CHECK (titulo_origen IN ('nombre', 'ia', 'usuario')),
      fecha date,
      precision text CHECK (precision IN ('dia', 'mes', 'anio')),
      fecha_origen text NOT NULL DEFAULT 'envio'
        CHECK (fecha_origen IN ('usuario', 'documento', 'inferido', 'envio')),
      llano text NOT NULL DEFAULT '',
      creado timestamptz NOT NULL DEFAULT now(),
      UNIQUE (espacio_id, id)
    )
    """,
    "CREATE INDEX ON elemento (espacio_id, fecha)",
    """
    CREATE TABLE version (
      elemento_id uuid NOT NULL,
      numero integer NOT NULL DEFAULT 1,
      espacio_id uuid NOT NULL,
      archivo_id uuid NOT NULL,
      creada timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (elemento_id, numero),
      UNIQUE (espacio_id, archivo_id),
      FOREIGN KEY (espacio_id, elemento_id) REFERENCES elemento (espacio_id, id) ON DELETE CASCADE,
      FOREIGN KEY (espacio_id, archivo_id) REFERENCES archivo (espacio_id, id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE dimension (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      nombre text NOT NULL,
      llano text NOT NULL,
      creada timestamptz NOT NULL DEFAULT now(),
      UNIQUE (espacio_id, llano),
      UNIQUE (espacio_id, id)
    )
    """,
    """
    CREATE TABLE entidad (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      dimension_id uuid,
      nombre text NOT NULL,
      llano text NOT NULL,
      clase text NOT NULL
        CHECK (clase IN ('valor', 'acontecimiento', 'persona', 'lugar', 'documento')),
      alias text[] NOT NULL DEFAULT '{}',
      llano_alias text NOT NULL DEFAULT '',
      creada timestamptz NOT NULL DEFAULT now(),
      UNIQUE (espacio_id, llano, clase),
      FOREIGN KEY (espacio_id, dimension_id) REFERENCES dimension (espacio_id, id)
    )
    """,
    # Polimórfica (RF-09): 2C une elementos entre sí sin cambiar el esquema.
    """
    CREATE TABLE relacion (
      espacio_id uuid NOT NULL REFERENCES espacio,
      origen_tipo text NOT NULL,
      origen_id uuid NOT NULL,
      tipo text NOT NULL CHECK (tipo IN ('pertenece_a', 'hace_referencia_a', 'es_evidencia_de',
        'es_version_de', 'sustituye_a', 'corrige_a', 'amplia_a', 'contradice_a', 'se_deriva_de',
        'esta_relacionado_con', 'ocurrio_durante', 'fue_producido_por', 'es_de_tipo',
        'es_material_de', 'usa_como_fuente', 'posible_duplicado_de', 'contenido_en')),
      destino_tipo text NOT NULL,
      destino_id uuid NOT NULL,
      estado text NOT NULL DEFAULT 'propuesta'
        CHECK (estado IN ('propuesta', 'confirmada', 'rechazada', 'reemplazada')),
      autor text NOT NULL DEFAULT 'sistema' CHECK (autor IN ('sistema', 'usuario')),
      confianza real NOT NULL,
      evidencia text NOT NULL DEFAULT '',
      creada timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (espacio_id, origen_id, tipo, destino_id)
    )
    """,
    "CREATE INDEX ON relacion (espacio_id, destino_id)",
    "GRANT SELECT, INSERT, UPDATE ON " + ", ".join(TABLAS) + " TO rag_app",
    # Lo ya conservado se organiza también: un contexto cerrado por cada envío antiguo.
    """
    INSERT INTO contexto (id, espacio_id, usuario_id, conversacion, abierto, ultimo, cerrado)
    SELECT r.id, r.espacio_id, r.usuario_id, r.conversacion, r.fecha, r.fecha, r.fecha
    FROM recepcion r WHERE EXISTS
      (SELECT 1 FROM tarea t WHERE t.recepcion_id = r.id AND t.estado = 'hecha')
    """,
    "UPDATE recepcion r SET contexto_id = r.id FROM contexto c WHERE c.id = r.id",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)
    for tabla in TABLAS:
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {tabla}_del_espacio ON {tabla}"
            " USING (espacio_id = rag_espacio_actual())"
            " WITH CHECK (espacio_id = rag_espacio_actual())"
        )


def downgrade() -> None:
    op.execute("ALTER TABLE recepcion DROP contexto_id")
    op.execute("DROP TABLE relacion, version, elemento, entidad, dimension, contexto")
