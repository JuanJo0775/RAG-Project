"""Parte del tope de IA de cada espacio (RQF-59)."""

from alembic import op

revision = "0022"
down_revision = "0021"

SUBIR = (
    "ALTER TABLE espacio ADD COLUMN parte_ia integer CHECK (parte_ia BETWEEN 1 AND 100)",
    # El tope vive en el entorno; se copia aquí al arrancar para que las colas puedan mirarlo.
    "CREATE TABLE ajuste_ia (unico boolean PRIMARY KEY DEFAULT true CHECK (unico),"
    " tope_micro bigint NOT NULL)",
    "CREATE FUNCTION rag_ia_frenada(uuid) RETURNS boolean LANGUAGE sql STABLE AS"
    " 'SELECT EXISTS (SELECT 1 FROM espacio e, ajuste_ia a WHERE e.id = $1"
    " AND e.parte_ia IS NOT NULL AND coalesce((SELECT sum(u.fichas * CASE WHEN"
    " strpos(u.modelo, ''lite'') > 0 THEN 1.5 ELSE 4.5 END) FROM uso_ia u"
    " WHERE u.espacio_id = e.id AND u.fecha >= date_trunc(''month'', now())), 0)"
    " >= a.tope_micro * e.parte_ia / 100)'",
)


def upgrade() -> None:
    for sentencia in SUBIR:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP FUNCTION rag_ia_frenada(uuid)")
    op.execute("DROP TABLE ajuste_ia")
    op.execute("ALTER TABLE espacio DROP COLUMN parte_ia")
