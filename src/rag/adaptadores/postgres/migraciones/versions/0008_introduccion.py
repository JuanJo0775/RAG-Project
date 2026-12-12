"""Quién ya vio la introducción (Entrega 2C).

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE usuario ADD introduccion_vista boolean NOT NULL DEFAULT false")
    op.execute("UPDATE usuario SET introduccion_vista = true")  # ya conocen el bot


def downgrade() -> None:
    op.execute("ALTER TABLE usuario DROP introduccion_vista")
