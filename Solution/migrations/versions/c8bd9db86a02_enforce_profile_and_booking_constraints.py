"""Enforce required profile text and unique venue locations and bookings.

Revision ID: c8bd9db86a02
Revises: a73d1f6b421c
"""

from alembic import op


revision = "c8bd9db86a02"
down_revision = "a73d1f6b421c"
branch_labels = None
depends_on = None

REQUIRED_FIELDS = (
    ("Artist", ("name", "city", "state")),
    ("Venue", ("name", "city", "state", "address")),
)


def upgrade():
    for table, fields in REQUIRED_FIELDS:
        for field in fields:
            op.create_check_constraint(
                f"ck_{table.lower()}_{field}_nonblank",
                table,
                f"{field} ~ '[^[:space:]]'",
            )
    op.create_unique_constraint(
        "uq_venue_location", "Venue", ["name", "address", "city", "state"]
    )
    op.create_unique_constraint(
        "uq_show_booking", "Show", ["artist_id", "venue_id", "start_time"]
    )


def downgrade():
    op.drop_constraint("uq_show_booking", "Show", type_="unique")
    op.drop_constraint("uq_venue_location", "Venue", type_="unique")
    for table, fields in REQUIRED_FIELDS:
        for field in fields:
            op.drop_constraint(f"ck_{table.lower()}_{field}_nonblank", table, type_="check")
