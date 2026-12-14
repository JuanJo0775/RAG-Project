"""Lo escrito de un archivo siendo sensible no va a ninguna IA, aunque luego no lo sea (DS-10)."""

from alembic import op

revision = "0029"
down_revision = "0028"


def upgrade() -> None:
    op.execute("ALTER TABLE recepcion ADD COLUMN reservado boolean NOT NULL DEFAULT false")
    # Lo ya guardado también cuenta: de un espacio o un archivo que hoy es sensible, reservado.
    op.execute(
        """
        UPDATE recepcion r SET reservado = true WHERE r.texto <> '' AND (
          EXISTS (SELECT 1 FROM espacio e WHERE e.id = r.espacio_id AND e.sensible)
          OR EXISTS (SELECT 1 FROM tarea t JOIN analisis a ON a.archivo_id = t.archivo_id
                     WHERE t.recepcion_id = r.id AND a.motivo = 'sensible')
          OR EXISTS (SELECT 1 FROM tarea t JOIN version v ON v.archivo_id = t.archivo_id
                     JOIN elemento el ON el.id = v.elemento_id
                     WHERE t.recepcion_id = r.id AND el.sensible))
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE recepcion DROP COLUMN reservado")
