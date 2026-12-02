"""Normalize artist and venue genres.

Revision ID: a73d1f6b421c
Revises: 4c58a9463dad
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "a73d1f6b421c"
down_revision = "4c58a9463dad"
branch_labels = None
depends_on = None

PROFILE_TABLES = (
    ("Artist", "ArtistGenre", "artist_id"),
    ("Venue", "VenueGenre", "venue_id"),
)

genre = sa.table("Genre", sa.column("id"), sa.column("name"))


def upgrade():
    # Keep profile writes from changing an array after it has been backfilled.
    op.execute('LOCK TABLE "Artist", "Venue" IN ACCESS EXCLUSIVE MODE')
    op.create_table(
        "Genre",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False, unique=True),
    )

    profiles = []
    for profile_name, link_name, profile_key in PROFILE_TABLES:
        link = op.create_table(
            link_name,
            sa.Column(
                profile_key,
                sa.Integer(),
                sa.ForeignKey(f"{profile_name}.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "genre_id",
                sa.Integer(),
                sa.ForeignKey("Genre.id"),
                primary_key=True,
            ),
        )
        profile = sa.table(profile_name, sa.column("id"), sa.column("genres"))
        memberships = sa.select(
            profile.c.id.label("profile_id"),
            sa.func.unnest(profile.c.genres).label("name"),
        ).subquery()
        profiles.append((profile_name, profile_key, link, memberships))

    genre_names = sa.union(
        *(sa.select(memberships.c.name) for _, _, _, memberships in profiles)
    )
    op.execute(genre.insert().from_select(["name"], genre_names))

    for profile_name, profile_key, link, memberships in profiles:
        rows = (
            sa.select(memberships.c.profile_id, genre.c.id)
            .join_from(memberships, genre, memberships.c.name == genre.c.name)
            .distinct()
        )
        op.execute(link.insert().from_select([profile_key, "genre_id"], rows))
        op.drop_column(profile_name, "genres")


def downgrade():
    op.execute(
        'LOCK TABLE "Artist", "Venue", "ArtistGenre", "VenueGenre", "Genre" '
        'IN ACCESS EXCLUSIVE MODE'
    )
    for profile_name, link_name, profile_key in PROFILE_TABLES:
        op.add_column(profile_name, sa.Column("genres", sa.ARRAY(sa.String())))
        profile = sa.table(profile_name, sa.column("id"), sa.column("genres"))
        link = sa.table(link_name, sa.column(profile_key), sa.column("genre_id"))

        names = (
            sa.select(sa.func.array_agg(postgresql.aggregate_order_by(
                genre.c.name, genre.c.name
            )))
            .select_from(link.join(genre, link.c.genre_id == genre.c.id))
            .where(link.c[profile_key] == profile.c.id)
            .correlate(profile)
            .scalar_subquery()
        )
        op.execute(profile.update().values(
            genres=sa.func.coalesce(names, postgresql.array([], type_=sa.String()))
        ))
        op.alter_column(profile_name, "genres", nullable=False)
        op.drop_table(link_name)

    op.drop_table("Genre")
