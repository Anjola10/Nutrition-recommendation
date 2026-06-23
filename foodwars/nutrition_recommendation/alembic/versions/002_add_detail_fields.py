"""add recipe and exercise detail fields

Revision ID: 002
Revises: 001
Create Date: 2026-06-15

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("foods", sa.Column("ingredients", sa.Text(), nullable=True))
    op.add_column("foods", sa.Column("recipe_steps", sa.Text(), nullable=True))
    op.add_column("exercises", sa.Column("sets_reps", sa.Text(), nullable=True))
    op.add_column("exercises", sa.Column("instructions", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("exercises", "instructions")
    op.drop_column("exercises", "sets_reps")
    op.drop_column("foods", "recipe_steps")
    op.drop_column("foods", "ingredients")
