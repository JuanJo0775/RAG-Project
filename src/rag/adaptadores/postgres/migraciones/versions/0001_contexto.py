"""Capa de contexto: espacio, usuario, membresía y eventos, con seguridad por filas."""

from alembic import op

revision = "0001"
down_revision = None

SUBIR = (
    """
    DO $$ BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rag_app') THEN
        CREATE ROLE rag_app NOLOGIN NOSUPERUSER NOBYPASSRLS;
      END IF;
    END $$
    """,
    # Desde PostgreSQL 16, crear un rol no basta para poder adoptarlo.
    "GRANT rag_app TO CURRENT_USER WITH SET TRUE",
    """
    CREATE FUNCTION rag_espacio_actual() RETURNS uuid LANGUAGE sql STABLE
    AS $$ SELECT NULLIF(current_setting('rag.espacio_id', true), '')::uuid $$
    """,
    """
    CREATE TABLE espacio (
      id uuid PRIMARY KEY,
      nombre text NOT NULL,
      proposito text,
      sensible boolean NOT NULL DEFAULT false,
      creado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE usuario (
      id uuid PRIMARY KEY,
      canal text NOT NULL,
      id_en_canal text NOT NULL,
      nombre text,
      estado text NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'revocado')),
      creado_en timestamptz NOT NULL DEFAULT now(),
      UNIQUE (canal, id_en_canal)
    )
    """,
    """
    CREATE TABLE membresia (
      espacio_id uuid NOT NULL REFERENCES espacio,
      usuario_id uuid NOT NULL REFERENCES usuario,
      rol text NOT NULL CHECK (rol IN ('administrador', 'miembro')),
      permisos text[] NOT NULL DEFAULT '{}' CHECK (permisos <@ ARRAY[
        'consultar', 'incorporar', 'corregir', 'exportar', 'depurar', 'administrar']),
      PRIMARY KEY (espacio_id, usuario_id)
    )
    """,
    "CREATE INDEX ON membresia (usuario_id)",
    """
    CREATE TABLE evento (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      fecha timestamptz NOT NULL,
      actor text NOT NULL,
      accion text NOT NULL,
      objetivo_tipo text NOT NULL,
      objetivo_id uuid NOT NULL,
      antes jsonb,
      despues jsonb,
      motivo text,
      fuente text,
      operacion text NOT NULL,
      UNIQUE (espacio_id, operacion, accion, objetivo_id)
    )
    """,
    "CREATE INDEX ON evento (espacio_id, fecha)",
    """
    CREATE FUNCTION rag_evento_inmutable() RETURNS trigger LANGUAGE plpgsql
    AS $$ BEGIN RAISE EXCEPTION 'evento es de solo inserción'; END $$
    """,
    """
    CREATE TRIGGER evento_sin_cambios BEFORE UPDATE OR DELETE ON evento
    FOR EACH ROW EXECUTE FUNCTION rag_evento_inmutable()
    """,
    """
    CREATE TRIGGER evento_sin_vaciado BEFORE TRUNCATE ON evento
    FOR EACH STATEMENT EXECUTE FUNCTION rag_evento_inmutable()
    """,
    "GRANT SELECT, INSERT, UPDATE ON espacio, usuario TO rag_app",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON membresia TO rag_app",
    "GRANT SELECT, INSERT ON evento TO rag_app",
    "ALTER TABLE espacio ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY espacio_del_espacio ON espacio
    USING (id = rag_espacio_actual()) WITH CHECK (id = rag_espacio_actual())
    """,
    "ALTER TABLE membresia ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY membresia_del_espacio ON membresia
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
    "ALTER TABLE evento ENABLE ROW LEVEL SECURITY",
    """
    CREATE POLICY evento_del_espacio ON evento
    USING (espacio_id = rag_espacio_actual()) WITH CHECK (espacio_id = rag_espacio_actual())
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    # El rol es de todo el servidor y puede servir a otras bases: se conserva.
    op.execute("DROP TABLE evento, membresia, usuario, espacio")
    op.execute("DROP FUNCTION rag_evento_inmutable(), rag_espacio_actual()")
