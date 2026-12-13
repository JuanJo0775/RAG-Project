"""PIN opcional de cada persona (RQF-68)."""

from alembic import op

revision = "0021"
down_revision = "0020"


def upgrade() -> None:
    op.execute(
        "CREATE TABLE pin (usuario_id uuid PRIMARY KEY REFERENCES usuario, sal bytea NOT NULL,"
        " huella bytea, propuesta bytea, esperando text, digitos text NOT NULL DEFAULT '',"
        " fallos integer NOT NULL DEFAULT 0, bloqueado_hasta timestamptz, visto timestamptz,"
        " confirmado_hasta timestamptz)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE pin")
