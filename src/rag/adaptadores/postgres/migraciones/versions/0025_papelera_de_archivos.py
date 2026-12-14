"""Borrar un archivo con papelera: lo borrado no se ve desde la aplicación (ADR-042)."""

from alembic import op

revision = "0025"
down_revision = "0024"

# Qué hace que una fila de cada tabla se vea. Las de abajo heredan de las de arriba.
_DEL_ARCHIVO = "EXISTS (SELECT 1 FROM archivo x WHERE x.id = {tabla}.archivo_id)"
_DEL_ELEMENTO = "EXISTS (SELECT 1 FROM elemento x WHERE x.id = {tabla}.elemento_id)"
VISIBLE = {
    "archivo": "borrar_en IS NULL",
    "elemento": "borrar_en IS NULL",
    "analisis": _DEL_ARCHIVO.format(tabla="analisis"),
    "contenido": _DEL_ARCHIVO.format(tabla="contenido"),
    "significado": _DEL_ARCHIVO.format(tabla="significado"),
    "version": _DEL_ARCHIVO.format(tabla="version"),
    "tarea": "archivo_id IS NULL OR " + _DEL_ARCHIVO.format(tabla="tarea"),
    "afirmacion": _DEL_ELEMENTO.format(tabla="afirmacion"),
    "mensaje_ligado": _DEL_ELEMENTO.format(tabla="mensaje_ligado"),
    "relacion": "origen_tipo <> 'elemento' OR EXISTS"
    " (SELECT 1 FROM elemento x WHERE x.id = relacion.origen_id)",
    "pregunta": "NOT EXISTS (SELECT 1 FROM unnest(pregunta.elementos) u(id)"
    " WHERE NOT EXISTS (SELECT 1 FROM elemento x WHERE x.id = u.id))",
}


def upgrade() -> None:
    for tabla in ("archivo", "elemento"):
        op.execute(f"ALTER TABLE {tabla} ADD borrar_en timestamptz")
    # Qué vigencia tenía el dato antes de que borrar otro la cambiara.
    op.execute("ALTER TABLE afirmacion ADD antes_de_borrar text")
    for tabla, visible in VISIBLE.items():
        # Restrictiva: se suma a la del espacio. Solo filtra lo que se lee; escribir no cambia.
        op.execute(
            f"CREATE POLICY {tabla}_no_borrado ON {tabla} AS RESTRICTIVE"
            f" USING ({visible}) WITH CHECK (true)"
        )


def downgrade() -> None:
    for tabla in VISIBLE:
        op.execute(f"DROP POLICY {tabla}_no_borrado ON {tabla}")
    for tabla in ("archivo", "elemento"):
        op.execute(f"ALTER TABLE {tabla} DROP borrar_en")
    op.execute("UPDATE afirmacion SET vigencia = antes_de_borrar WHERE antes_de_borrar IS NOT NULL")
    op.execute("ALTER TABLE afirmacion DROP antes_de_borrar")
