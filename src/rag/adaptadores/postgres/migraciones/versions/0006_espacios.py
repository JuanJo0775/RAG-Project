"""Espacios de trabajo: asignación por usuario, tamaño por espacio y segundo paso (AMP-002)."""

from alembic import op

revision = "0006"
down_revision = "0005"

SUBIR = (
    """
    ALTER TABLE usuario
      ADD asignacion_bytes bigint NOT NULL DEFAULT 5000000000,
      ADD max_espacios integer NOT NULL DEFAULT 2,
      ADD max_personas integer NOT NULL DEFAULT 3,
      ADD tipos text[],
      ADD tamano_max bigint NOT NULL DEFAULT 52428800,
      ADD permite_2_copias boolean NOT NULL DEFAULT true
    """,
    "ALTER TABLE usuario DROP CONSTRAINT usuario_estado_check",
    """
    ALTER TABLE usuario ADD CONSTRAINT usuario_estado_check
      CHECK (estado IN ('pendiente', 'activo', 'suspendido', 'revocado'))
    """,
    """
    ALTER TABLE espacio
      ADD dueno_id uuid REFERENCES usuario,
      ADD tipo text NOT NULL DEFAULT 'privado' CHECK (tipo IN ('privado', 'compartido')),
      ADD tamano_bytes bigint NOT NULL DEFAULT 5000000000,
      ADD tipos text[],
      ADD tamano_max bigint,
      ADD aviso_cuota smallint NOT NULL DEFAULT 0
    """,
    # Lo que ya existe: el espacio de la administración, con su dueño.
    """
    UPDATE espacio e SET dueno_id = m.usuario_id FROM membresia m
    WHERE m.espacio_id = e.id AND m.rol = 'administrador'
    """,
    "ALTER TABLE membresia ADD alta timestamptz NOT NULL DEFAULT now(), ADD baja timestamptz",
    "ALTER TABLE invitacion ADD compartida boolean NOT NULL DEFAULT false",
    "ALTER TABLE tarea ADD reservado bigint NOT NULL DEFAULT 0, ADD copias smallint",
    "ALTER TABLE tarea DROP CONSTRAINT tarea_estado_check",
    """
    ALTER TABLE tarea ADD CONSTRAINT tarea_estado_check
      CHECK (estado IN ('pendiente', 'en_curso', 'reintentar', 'hecha', 'rechazada'))
    """,
    # Tablas del sistema: sin espacio y sin permiso para rag_app (solo sistema.py, ADR-020).
    """
    CREATE TABLE invitacion_persona (
      huella text PRIMARY KEY,
      emitida_por uuid NOT NULL REFERENCES usuario,
      vence timestamptz NOT NULL,
      usada boolean NOT NULL DEFAULT false
    )
    """,
    """
    CREATE TABLE sesion (
      usuario_id uuid PRIMARY KEY REFERENCES usuario,
      espacio_activo uuid REFERENCES espacio,
      modo text NOT NULL DEFAULT 'mi_espacio' CHECK (modo IN ('mi_espacio', 'control')),
      control_hasta timestamptz,
      pendiente text
    )
    """,
    """
    CREATE TABLE segundo_factor (
      usuario_id uuid PRIMARY KEY REFERENCES usuario,
      secreto bytea NOT NULL,
      ultimo_paso bigint NOT NULL DEFAULT 0,
      respaldo text[] NOT NULL DEFAULT '{}',
      fallos integer NOT NULL DEFAULT 0,
      bloqueado_hasta timestamptz
    )
    """,
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP TABLE segundo_factor, sesion, invitacion_persona")
    op.execute("ALTER TABLE tarea DROP CONSTRAINT tarea_estado_check")
    op.execute("UPDATE tarea SET estado = 'hecha' WHERE estado = 'rechazada'")
    op.execute(
        "ALTER TABLE tarea ADD CONSTRAINT tarea_estado_check"
        " CHECK (estado IN ('pendiente', 'en_curso', 'reintentar', 'hecha'))"
    )
    op.execute("ALTER TABLE tarea DROP reservado, DROP copias")
    op.execute("ALTER TABLE invitacion DROP compartida")
    op.execute("ALTER TABLE membresia DROP alta, DROP baja")
    op.execute(
        "ALTER TABLE espacio DROP dueno_id, DROP tipo, DROP tamano_bytes, DROP tipos,"
        " DROP tamano_max, DROP aviso_cuota"
    )
    op.execute("ALTER TABLE usuario DROP CONSTRAINT usuario_estado_check")
    op.execute("UPDATE usuario SET estado = 'revocado' WHERE estado IN ('pendiente', 'suspendido')")
    op.execute(
        "ALTER TABLE usuario ADD CONSTRAINT usuario_estado_check"
        " CHECK (estado IN ('activo', 'revocado'))"
    )
    op.execute(
        "ALTER TABLE usuario DROP asignacion_bytes, DROP max_espacios, DROP max_personas,"
        " DROP tipos, DROP tamano_max, DROP permite_2_copias"
    )
