"""Initial CloudMate schema."""

from alembic import op

from app import models  # noqa: F401
from app.db import Base

revision = "20261216_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind())


def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
