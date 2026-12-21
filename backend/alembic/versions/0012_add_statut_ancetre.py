"""statut des pigeons : valeur 'ancetre' (ancêtre hors colombier)

Revision ID: 0012_add_statut_ancetre
Revises: 0011_plan_day_columns_to_text
Create Date: 2026-12-21
"""
from alembic import op

revision = '0012_add_statut_ancetre'
down_revision = '0011_plan_day_columns_to_text'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE statut ADD VALUE IF NOT EXISTS 'ancetre'")


def downgrade() -> None:
    # PostgreSQL ne sait pas retirer une valeur d'un enum ; la laisser est sans
    # effet sur l'ancien code tant qu'aucun pigeon n'a ce statut.
    pass
