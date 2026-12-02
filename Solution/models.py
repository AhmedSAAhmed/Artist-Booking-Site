from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_, func, select

db = SQLAlchemy()


class Genre(db.Model):
    __tablename__ = "Genre"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False, unique=True)


artist_genre = db.Table(
    "ArtistGenre",
    db.Column(
        "artist_id", db.Integer,
        db.ForeignKey("Artist.id", ondelete="CASCADE"), primary_key=True,
    ),
    db.Column("genre_id", db.Integer, db.ForeignKey("Genre.id"), primary_key=True),
)

venue_genre = db.Table(
    "VenueGenre",
    db.Column(
        "venue_id", db.Integer,
        db.ForeignKey("Venue.id", ondelete="CASCADE"), primary_key=True,
    ),
    db.Column("genre_id", db.Integer, db.ForeignKey("Genre.id"), primary_key=True),
)


class Venue(db.Model):
    __tablename__ = 'Venue'
    __table_args__ = (
        db.CheckConstraint("name ~ '[^[:space:]]'", name="ck_venue_name_nonblank"),
        db.CheckConstraint("city ~ '[^[:space:]]'", name="ck_venue_city_nonblank"),
        db.CheckConstraint("state ~ '[^[:space:]]'", name="ck_venue_state_nonblank"),
        db.CheckConstraint("address ~ '[^[:space:]]'", name="ck_venue_address_nonblank"),
        db.UniqueConstraint("name", "address", "city", "state", name="uq_venue_location"),
    )

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String, nullable=False)

    city = db.Column(db.String(120), nullable=False)

    state = db.Column(db.String(120), nullable=False)

    address = db.Column(db.String(120), nullable=False)

    phone = db.Column(db.String(120))

    image_link = db.Column(db.String(500))

    facebook_link = db.Column(db.String(120))

    genre_records = db.relationship("Genre", secondary=venue_genre, order_by=Genre.name)

    website_link = db.Column(db.String(120))

    seeking_talent = db.Column(db.Boolean, nullable=False, default=False)

    seeking_description = db.Column(db.String(500))

    created_time = db.Column(db.DateTime, nullable=False, default=lambda:datetime.now(timezone.utc))

    shows = db.relationship('Show', backref='venue', lazy=True, cascade='all, delete-orphan')

    @property
    def genres(self):
        return [genre.name for genre in self.genre_records]

    def __repr__(self):
        return f'<Venue {self.id}: {self.name}>'

class Artist(db.Model):
    __tablename__ = 'Artist'
    __table_args__ = (
        db.CheckConstraint("name ~ '[^[:space:]]'", name="ck_artist_name_nonblank"),
        db.CheckConstraint("city ~ '[^[:space:]]'", name="ck_artist_city_nonblank"),
        db.CheckConstraint("state ~ '[^[:space:]]'", name="ck_artist_state_nonblank"),
    )

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String, nullable=False)

    city = db.Column(db.String(120), nullable=False)

    state = db.Column(db.String(120), nullable=False)

    phone = db.Column(db.String(120))

    image_link = db.Column(db.String(500))

    facebook_link = db.Column(db.String(120))

    genre_records = db.relationship("Genre", secondary=artist_genre, order_by=Genre.name)

    website_link = db.Column(db.String(120))

    seeking_venue = db.Column(db.Boolean, nullable=False, default=False)

    seeking_description = db.Column(db.String(500))

    created_time = db.Column(db.DateTime, nullable=False, default=lambda:datetime.now(timezone.utc))

    shows = db.relationship('Show', backref='artist', lazy=True, cascade='all, delete-orphan')

    @property
    def genres(self):
        return [genre.name for genre in self.genre_records]

    def __repr__(self):
        return f'<Artist {self.id}: {self.name}>'

class Show(db.Model):
    __tablename__ = 'Show'
    __table_args__ = (
        db.UniqueConstraint("artist_id", "venue_id", "start_time", name="uq_show_booking"),
    )

    id = db.Column(db.Integer, primary_key=True)

    venue_id = db.Column(db.Integer, db.ForeignKey('Venue.id'), nullable=False)

    artist_id = db.Column(db.Integer, db.ForeignKey('Artist.id'), nullable=False)

    start_time = db.Column(db.DateTime, nullable=False, default=lambda:datetime.now(timezone.utc))

    def __repr__(self):
        return f'<Show {self.id}: {self.venue_id} - {self.artist_id}>'

def select_profiles_with_upcoming_shows(profile, show_profile_id, cutoff, *extra_columns):
    columns = (profile.id, profile.name, *extra_columns)
    # Filter the joined shows while preserving profiles with no upcoming shows.
    return (
        select(*columns, func.count(Show.id).label("num_upcoming_shows"))
        .select_from(profile)
        .outerjoin(Show, and_(show_profile_id == profile.id, Show.start_time > cutoff))
        .group_by(*columns)
    )
