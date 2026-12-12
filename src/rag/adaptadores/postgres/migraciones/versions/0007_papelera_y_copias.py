"""Papelera y vaciado de espacios, y ajustes de copias (Entrega 2A, RQF-61, RQF-65)."""

from alembic import op

revision = "0007"
down_revision = "0006"

SUBIR = (
    """
    ALTER TABLE espacio
      ADD estado text NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'en_papelera')),
      ADD borrar_en timestamptz,
      ADD vaciar_pendiente boolean NOT NULL DEFAULT false
    """,
    # Del sistema: sin permisos para rag_app; solo lo toca sistema.py (ADR-020).
    """
    CREATE TABLE ajuste_copia (
      id uuid PRIMARY KEY,
      espacio_id uuid NOT NULL REFERENCES espacio,
      archivo_id uuid NOT NULL,
      accion text NOT NULL CHECK (accion IN ('reponer', 'retirar')),
      estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'hecha')),
      intentos integer NOT NULL DEFAULT 0,
      error text,
      no_antes_de timestamptz NOT NULL DEFAULT now(),
      UNIQUE (archivo_id, accion)
    )
    """,
    "CREATE INDEX ON ajuste_copia (no_antes_de) WHERE estado = 'pendiente'",
    # Los eventos siguen siendo de solo inserción; solo la depuración de un espacio (AC-15)
    # puede borrarlos, y rag_app no tiene permiso de borrado sobre ellos.
    """
    CREATE OR REPLACE FUNCTION rag_evento_inmutable() RETURNS trigger LANGUAGE plpgsql
    AS $$ BEGIN
      IF TG_OP = 'DELETE' AND current_setting('rag.depuracion', true) = 'on' THEN
        RETURN OLD;
      END IF;
      RAISE EXCEPTION 'evento es de solo inserción';
    END $$
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION rag_evento_inmutable() RETURNS trigger LANGUAGE plpgsql
        AS $$ BEGIN RAISE EXCEPTION 'evento es de solo inserción'; END $$
        """
    )
    op.execute("DROP TABLE ajuste_copia")
    op.execute("ALTER TABLE espacio DROP estado, DROP borrar_en, DROP vaciar_pendiente")
