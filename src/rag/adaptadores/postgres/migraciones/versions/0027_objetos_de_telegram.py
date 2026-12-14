"""En qué mensaje quedó cada copia guardada en Telegram (ADR-050)."""

from alembic import op

revision = "0027"
down_revision = "0026"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE objeto_telegram (
          objeto text PRIMARY KEY,
          chat text NOT NULL,
          mensaje text NOT NULL,
          referencia text NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE objeto_telegram")
