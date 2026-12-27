"""Второй учебный зал: зал участника, зал пункта и переключатель недели."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "021_second_hall"
down_revision: Union[str, None] = "020_assignment_slip_given"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    return column in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    # Колонки могла уже добавить ensure_required_columns (core/database.py)
    if not _has_column("participants", "hall_preference"):
        with op.batch_alter_table("participants") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "hall_preference",
                    sa.String(),
                    nullable=False,
                    server_default="main",
                )
            )
    if not _has_column("assignments", "hall"):
        with op.batch_alter_table("assignments") as batch_op:
            batch_op.add_column(sa.Column("hall", sa.Integer(), nullable=False, server_default="1"))
    if not _has_column("weeks", "second_hall"):
        with op.batch_alter_table("weeks") as batch_op:
            batch_op.add_column(sa.Column("second_hall", sa.Boolean(), nullable=True))


def downgrade() -> None:
    if _has_column("weeks", "second_hall"):
        with op.batch_alter_table("weeks") as batch_op:
            batch_op.drop_column("second_hall")
    if _has_column("assignments", "hall"):
        with op.batch_alter_table("assignments") as batch_op:
            batch_op.drop_column("hall")
    if _has_column("participants", "hall_preference"):
        with op.batch_alter_table("participants") as batch_op:
            batch_op.drop_column("hall_preference")
