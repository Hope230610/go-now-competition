"""Merge runtime observability and route persistence migration heads.

Revision ID: 038
Revises: 037, 010_runtime_observability
Create Date: 2026-06-07
"""

from typing import Sequence, Union


revision: str = "038"
down_revision: Union[str, tuple[str, str], None] = (
    "037",
    "010_runtime_observability",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
