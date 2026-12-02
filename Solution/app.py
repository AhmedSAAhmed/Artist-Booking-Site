#----------------------------------------------------------------------------#
# Imports
#----------------------------------------------------------------------------#
from datetime import datetime

from babel.dates import format_datetime as format_babel_datetime
from dateutil.parser import parse
from flask import Flask, render_template, request, flash, redirect, url_for, jsonify
from flask_migrate import Migrate
from flask_moment import Moment
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from forms import ArtistForm, ShowForm, VenueForm
from models import db, Venue, Artist, Show, Genre, select_profiles_with_upcoming_shows
#----------------------------------------------------------------------------#
# App Config.
#----------------------------------------------------------------------------#

app = Flask(__name__)
moment = Moment(app)
app.config.from_object('config')
db.init_app(app)
migrate = Migrate(app, db)


def genres_for(names):
  names = sorted(set(names or []))
  if not names:
    return []

  statement = insert(Genre).values([{"name": name} for name in names])
  db.session.execute(
    statement.on_conflict_do_nothing(index_elements=[Genre.name])
  )
  return db.session.scalars(
    select(Genre).where(Genre.name.in_(names)).order_by(Genre.name)
  ).all()


def include_saved_genres(form, profile):
  known = {value for value, _ in form.genres.choices}
  form.genres.choices.extend(
    (name, name) for name in profile.genres if name not in known
  )


def violates_constraint(error, name):
  if not isinstance(error, IntegrityError):
    return False
  return getattr(getattr(error.orig, 'diag', None), 'constraint_name', None) == name


#----------------------------------------------------------------------------#
# Filters.
#----------------------------------------------------------------------------#

def format_datetime(value, format='medium'):
  date = parse(value)
  if format == 'full':
      format="EEEE MMMM, d, y 'at' h:mma"
  elif format == 'medium':
      format="EE MM, dd, y h:mma"
  return format_babel_datetime(date, format, locale='en')

app.jinja_env.filters['datetime'] = format_datetime

#----------------------------------------------------------------------------#
# Controllers.
#----------------------------------------------------------------------------#

@app.route('/')
def index():
  return render_template('pages/home.html')


#  Venues
#  ----------------------------------------------------------------

@app.route('/venues')
def venues():
  statement = select_profiles_with_upcoming_shows(
    Venue, Show.venue_id, datetime.now(), Venue.city, Venue.state
  ).order_by(Venue.city, Venue.state, Venue.name, Venue.id)
  areas = {}
  for row in db.session.execute(statement).mappings():
    area = (row['city'], row['state'])
    venue_list = areas.setdefault(area, [])
    venue_list.append(dict(id=row['id'], name=row['name'],
                           num_upcoming_shows=row['num_upcoming_shows']))
  data = [dict(city=city, state=state, venues=items) for (city, state), items in areas.items()]
  return render_template('pages/venues.html', areas=data)

@app.route('/venues/search', methods=['POST'])
def search_venues():
  search_term = request.form.get('search_term', '')
  statement = (
    select_profiles_with_upcoming_shows(Venue, Show.venue_id, datetime.now())
    .where(Venue.name.ilike(f'%{search_term}%'))
    .order_by(Venue.name, Venue.id)
  )
  data = [dict(row) for row in db.session.execute(statement).mappings()]
  return render_template('pages/search_venues.html', results=dict(count=len(data), data=data),
                         search_term=search_term)

@app.route('/venues/<int:venue_id>')
def show_venue(venue_id):
  venue = db.get_or_404(Venue, venue_id)
  now = datetime.now()
  performances = (
    select(Artist, Show.start_time)
    .select_from(Show)
    .join(Show.artist)
    .where(Show.venue_id == venue_id)
  )
  past_shows = [
    dict(artist_id=artist.id, artist_name=artist.name,
         artist_image_link=artist.image_link, start_time=start_time.isoformat())
    for artist, start_time in db.session.execute(
      performances.where(Show.start_time <= now).order_by(Show.start_time.desc(), Show.id)
    )
  ]
  upcoming_shows = [
    dict(artist_id=artist.id, artist_name=artist.name,
         artist_image_link=artist.image_link, start_time=start_time.isoformat())
    for artist, start_time in db.session.execute(
      performances.where(Show.start_time > now).order_by(Show.start_time, Show.id)
    )
  ]

  data = {
    "id": venue.id,
    "name": venue.name,
    "genres": venue.genres,
    "address": venue.address,
    "city": venue.city,
    "state": venue.state,
    "phone": venue.phone,
    "website": venue.website_link,
    "facebook_link": venue.facebook_link,
    "seeking_talent": venue.seeking_talent,
    "seeking_description": venue.seeking_description,
    "image_link": venue.image_link,
    "past_shows": past_shows,
    "upcoming_shows": upcoming_shows,
    "upcoming_shows_count": len(upcoming_shows)
  }
  return render_template('pages/show_venue.html', venue=data)

#  Create Venue
#  ----------------------------------------------------------------

@app.route('/venues/create', methods=['GET'])
def create_venue_form():
  form = VenueForm()
  return render_template('forms/new_venue.html', form=form)

@app.route('/venues/create', methods=['POST'])
def create_venue_submission():
  form = VenueForm()
  if not form.validate_on_submit():
    return render_template('forms/new_venue.html', form=form), 422
  try:
    venue = Venue(
      name=form.name.data,
      city=form.city.data,
      state=form.state.data,
      address=form.address.data,
      phone=form.phone.data,
      genre_records=genres_for(form.genres.data),
      facebook_link=form.facebook_link.data,
      image_link=form.image_link.data,
      website_link=form.website_link.data,
      seeking_talent=form.seeking_talent.data,
      seeking_description=form.seeking_description.data
    )
    db.session.add(venue)
    db.session.commit()
    flash(f'Venue {form.name.data} was successfully listed!')
  except SQLAlchemyError as error:
    db.session.rollback()
    if violates_constraint(error, 'uq_venue_location'):
      flash('A venue with this name and address is already listed in this city and state.')
      return render_template('forms/new_venue.html', form=form), 409
    app.logger.exception('Venue creation failed')
    flash('The venue could not be listed.')
    return render_template('forms/new_venue.html', form=form), 500
  return render_template('pages/home.html')


@app.route('/venues/<int:venue_id>', methods=['DELETE'])
def delete_venue(venue_id):
  error = False
  try:
    venue = db.get_or_404(Venue, venue_id)
    venue_name = venue.name
    db.session.delete(venue)
    db.session.commit()
    flash(f'Venue {venue_name} was successfully deleted!')
  except Exception as e:
    error = True
    db.session.rollback()
    print(e)
    flash('An error occurred. Venue could not be deleted.')
  finally:
    db.session.close()
  return jsonify({'success': not error})


#  Artists
#  ----------------------------------------------------------------
@app.route('/artists')
def artists():
  all_artist = Artist.query.all()
  data = []
  for artist in all_artist:
    data.append({
      "id": artist.id,
      "name": artist.name
    })
  return render_template('pages/artists.html', artists=data)

@app.route('/artists/search', methods=['POST'])
def search_artists():
  search_term = request.form.get('search_term', '')
  statement = (
    select_profiles_with_upcoming_shows(Artist, Show.artist_id, datetime.now())
    .where(Artist.name.ilike(f'%{search_term}%'))
    .order_by(Artist.name, Artist.id)
  )
  data = [dict(row) for row in db.session.execute(statement).mappings()]
  return render_template('pages/search_artists.html', results=dict(count=len(data), data=data),
                         search_term=search_term)

@app.route('/artists/<int:artist_id>')
def show_artist(artist_id):
  artist = db.get_or_404(Artist, artist_id)
  now = datetime.now()
  performances = (
    select(Venue, Show.start_time)
    .select_from(Show)
    .join(Show.venue)
    .where(Show.artist_id == artist_id)
  )
  venues_performed = {}
  for venue, start_time in db.session.execute(
    performances.where(Show.start_time <= now).order_by(Show.start_time.desc(), Show.id)
  ):
    history = venues_performed.setdefault(
      venue.id,
      dict(id=venue.id, name=venue.name, image_link=venue.image_link, dates=[]),
    )
    history['dates'].append(start_time.isoformat())

  upcoming_shows = [
    dict(venue_id=venue.id, venue_name=venue.name,
         venue_image_link=venue.image_link, start_time=start_time.isoformat())
    for venue, start_time in db.session.execute(
      performances.where(Show.start_time > now).order_by(Show.start_time, Show.id)
    )
  ]

  data = {
    "id": artist.id,
    "name": artist.name,
    "genres": artist.genres,
    "city": artist.city,
    "state": artist.state,
    "phone": artist.phone,
    "website": artist.website_link,
    "facebook_link": artist.facebook_link,
    "seeking_venue": artist.seeking_venue,
    "seeking_description": artist.seeking_description,
    "image_link": artist.image_link,
    "venues_performed": venues_performed.values(),
    "upcoming_shows": upcoming_shows,
    "upcoming_shows_count": len(upcoming_shows)
  }
  return render_template('pages/show_artist.html', artist=data)

#  Update
#  ----------------------------------------------------------------
@app.route('/artists/<int:artist_id>/edit', methods=['GET'])
def edit_artist(artist_id):
  artist = db.get_or_404(Artist, artist_id)
  form = ArtistForm(obj=artist)
  include_saved_genres(form, artist)
  return render_template('forms/edit_artist.html', form=form, artist=artist)

@app.route('/artists/<int:artist_id>/edit', methods=['POST'])
def edit_artist_submission(artist_id):
  artist = db.get_or_404(Artist, artist_id)
  form = ArtistForm()
  include_saved_genres(form, artist)
  if not form.validate_on_submit():
    return render_template('forms/edit_artist.html', form=form, artist=artist), 422
  try:
    artist.name = form.name.data
    artist.city = form.city.data
    artist.state = form.state.data
    artist.phone = form.phone.data
    artist.genre_records = genres_for(form.genres.data)
    artist.facebook_link = form.facebook_link.data
    artist.image_link = form.image_link.data
    artist.website_link = form.website_link.data
    artist.seeking_venue = form.seeking_venue.data
    artist.seeking_description = form.seeking_description.data
    db.session.commit()
    flash('Artist ' + form.name.data + ' was successfully updated!')
  except SQLAlchemyError:
    db.session.rollback()
    app.logger.exception('Artist update failed')
    flash('The artist could not be updated.')
    return render_template('forms/edit_artist.html', form=form, artist=artist), 500

  return redirect(url_for('show_artist', artist_id=artist_id))

@app.route('/venues/<int:venue_id>/edit', methods=['GET'])
def edit_venue(venue_id):
  venue = db.get_or_404(Venue, venue_id)
  form = VenueForm(obj=venue)
  include_saved_genres(form, venue)
  return render_template('forms/edit_venue.html', form=form, venue=venue)

@app.route('/venues/<int:venue_id>/edit', methods=['POST'])
def edit_venue_submission(venue_id):
  venue = db.get_or_404(Venue, venue_id)
  form = VenueForm()
  include_saved_genres(form, venue)
  if not form.validate_on_submit():
    return render_template('forms/edit_venue.html', form=form, venue=venue), 422
  try:
    venue.name = form.name.data
    venue.city = form.city.data
    venue.state = form.state.data
    venue.address = form.address.data
    venue.phone = form.phone.data
    venue.genre_records = genres_for(form.genres.data)
    venue.image_link = form.image_link.data
    venue.website_link = form.website_link.data
    venue.facebook_link = form.facebook_link.data
    venue.seeking_talent = form.seeking_talent.data
    venue.seeking_description = form.seeking_description.data
    db.session.commit()
    flash('Venue ' + form.name.data + ' was successfully updated!')
  except SQLAlchemyError as error:
    db.session.rollback()
    if violates_constraint(error, 'uq_venue_location'):
      flash('A venue with this name and address is already listed in this city and state.')
      return render_template('forms/edit_venue.html', form=form, venue=venue), 409
    app.logger.exception('Venue update failed')
    flash('The venue could not be updated.')
    return render_template('forms/edit_venue.html', form=form, venue=venue), 500

  return redirect(url_for('show_venue', venue_id=venue_id))

#  Create Artist
#  ----------------------------------------------------------------

@app.route('/artists/create', methods=['GET'])
def create_artist_form():
  form = ArtistForm()
  return render_template('forms/new_artist.html', form=form)

@app.route('/artists/create', methods=['POST'])
def create_artist_submission():
  form = ArtistForm()
  if not form.validate_on_submit():
    return render_template('forms/new_artist.html', form=form), 422
  try:
    artist = Artist(
      name=form.name.data,
      city=form.city.data,
      state=form.state.data,
      phone=form.phone.data,
      genre_records=genres_for(form.genres.data),
      facebook_link=form.facebook_link.data,
      image_link=form.image_link.data,
      website_link=form.website_link.data,
      seeking_venue=form.seeking_venue.data,
      seeking_description=form.seeking_description.data
    )
    db.session.add(artist)
    db.session.commit()
    flash('Artist '+ form.name.data + ' was successfully listed!')
  except SQLAlchemyError:
    db.session.rollback()
    app.logger.exception('Artist creation failed')
    flash('The artist could not be listed.')
    return render_template('forms/new_artist.html', form=form), 500
  return render_template('pages/home.html')


#  Shows
#  ----------------------------------------------------------------

@app.route('/shows')
def shows():
  all_shows = Show.query.all()
  data = []
  for show in all_shows:
    data.append({
      "venue_id": show.venue_id,
      "venue_name": show.venue.name,
      "artist_id": show.artist_id,
      "artist_name": show.artist.name,
      "artist_image_link": show.artist.image_link,
      "start_time": show.start_time.isoformat()
    })
  return render_template('pages/shows.html', shows=data)

@app.route('/shows/create')
def create_shows():
  form = ShowForm()
  return render_template('forms/new_show.html', form=form)

@app.route('/shows/create', methods=['POST'])
def create_show_submission():
  form = ShowForm()
  if not form.validate_on_submit():
    return render_template('forms/new_show.html', form=form), 422
  try:
    artist = db.session.get(Artist, form.artist_id.data)
    venue = db.session.get(Venue, form.venue_id.data)

    if not artist:
      flash(f'Show could not be listed: Artist ID {form.artist_id.data} does not exist.')
      return render_template('forms/new_show.html', form=form), 422

    if not venue:
      flash(f'Show could not be listed: Venue ID {form.venue_id.data} does not exist.')
      return render_template('forms/new_show.html', form=form), 422

    show = Show(
      artist_id=form.artist_id.data,
      venue_id=form.venue_id.data,
      start_time=form.start_time.data
    )
    db.session.add(show)
    db.session.commit()
    flash('Show was successfully listed!')
  except SQLAlchemyError as error:
    db.session.rollback()
    if violates_constraint(error, 'uq_show_booking'):
      flash('This artist already has a show at this venue at that time.')
      return render_template('forms/new_show.html', form=form), 409
    app.logger.exception('Show creation failed')
    flash('The show could not be listed.')
    return render_template('forms/new_show.html', form=form), 500
  return render_template('pages/home.html')

@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def server_error(error):
    return render_template('errors/500.html'), 500


if __name__ == '__main__':
    app.run()
