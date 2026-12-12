"""Define the Flask application and its routes."""

import sqlite3
from urllib.parse import urlencode
import secrets
from functools import wraps
import markupsafe
from flask import Flask
from flask import abort, flash, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.exceptions import HTTPException
import config
import utils
from events import (
    add_event as add_event_in_db,
    can_user_modify,
    get_event,
    get_events_seen_by,
    update_event,
    delete_event as delete_event_in_db,
    search as search_in_db,  # cross-table search orchestration
    event_exists,
    DEFAULT_SORT,
    SORT_ORDERS,
)
from messages import (
    add_message,
    delete_message,
    get_message,
    get_messages_by_user,
    get_messages_for_event,
    update_message,
)
from viewings import (
    add_viewing,
    get_viewing_user_ids,
    get_viewings_for,
    remove_viewing,
)
from tags import (
    add_tagging,
    get_event_tags_with_counts,
    get_or_create_tag,
    get_tags,
    get_tags_for,
    remove_tagging,
)
from users import (
    create_user as create_user_in_db,  # app.py has its own create_user route function
    get_all_users,
    get_other_users,
    get_usernames_for,
    search_user_and_password,
)

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

# Length limits for user input (in characters)
MAX_USERNAME_LENGTH = 50
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 64
MAX_MESSAGE_LENGTH = 500
MAX_TAG_LENGTH = 50
MAX_NAME_LENGTH = 200  # movie titles and locations
USERNAME_EXTRA_CHARS = "_.-"  # allowed in usernames besides letters and digits
USERNAME_CHARS_TEXT = "kirjaimet, numerot, ja merkit " + " ".join(USERNAME_EXTRA_CHARS)

# Requirement texts for the signup form tooltips, derived from the limits
# above so they can't drift out of sync with the real validation.
app.jinja_env.globals["username_requirements"] = (
    f"1–{MAX_USERNAME_LENGTH} merkkiä. Vain {USERNAME_CHARS_TEXT}."
)
app.jinja_env.globals["password_requirements"] = (
    f"{MIN_PASSWORD_LENGTH}–{MAX_PASSWORD_LENGTH} merkkiä."
)


def check_csrf():
    """Abort with 403 if the form's CSRF token doesn't match the session."""
    if request.form["csrf_token"] != session["csrf_token"]:
        abort(403)


def login_required(f):
    """Redirect anonymous visitors to /login with a flash.
    Place directly under @app.route."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        """Preserve the wrapped view's metadata; check login before calling it."""
        if "user_id" not in session:
            flash("Ole hyvä, ja kirjaudu sisään.")
            # Remember where the user was headed so login can send them back.
            session["next"] = request.full_path.rstrip("?")
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper

def redirect_after_message_change(event_id):
    """After editing or deleting a message, return to the page the request
    came from: the profile page when the request says next=profile
    (whitelisted, so the value can't be abused as an open redirect),
    otherwise the event page."""
    if request.values.get("next") == "profile":
        return redirect(f"/profile/{session['user_id']}")
    return redirect(f"/event/{event_id}")


def pick_sort():
    """Read the sort query param, falling back to the default for
    missing or unknown values."""
    sort = request.args.get("sort", DEFAULT_SORT)
    return sort if sort in SORT_ORDERS else DEFAULT_SORT


def pick_page():
    """Read the page query param; invalid or out-of-range values are
    clamped later against the real page count."""
    return request.args.get("page", 1, type=int) or 1


def page_url(page):
    """Current URL with the page param set to `page` (dropped on page 1)."""
    args = request.args.to_dict()
    if page <= 1:
        args.pop("page", None)
    else:
        args["page"] = str(page)
    qs = urlencode(args)
    return f"{request.path}?{qs}" if qs else request.path


app.jinja_env.globals["page_url"] = page_url

ERROR_TEXTS = {
    400: "Pyyntö oli virheellinen.",
    403: "Sinulla ei ole oikeutta tähän sivuun.",
    404: "Haettua sivua ei löytynyt.",
    405: "Pyyntötapa ei ole sallittu.",
    500: "Sivustolla tapahtui odottamaton virhe. Yritä uudelleen.",
}

DB_ERROR_TEXT = (
    "Tietokantavirhe. Voit yrittää toimintoa uudelleen. "
    "Jos ongelma jatkuu, ota yhteyttä ylläpitäjään."
)


@app.errorhandler(sqlite3.Error)
def handle_database_error(_e):
    """Graceful page or flash for every database failure.

    After a form submission (the usual way a database error happens) a
    flash plus redirect shows the message on a working page. On GET the
    page itself may be the broken one, so render the error page instead
    of redirecting into a possible loop.
    """
    app.logger.exception("Database error")
    if request.method == "POST":
        flash(DB_ERROR_TEXT, "error")
        return redirect("/")
    return render_template(
        "error.html", code=500, heading="Tietokantavirhe", text=DB_ERROR_TEXT), 500


@app.errorhandler(HTTPException)
def handle_http_exception(e):
    """Friendly page for aborts and routing errors (403, 404, 405, ...)."""
    return render_template(
        "error.html", code=e.code, heading=e.name,
        text=ERROR_TEXTS.get(e.code, e.description)), e.code


@app.errorhandler(Exception)
def handle_exception(_e):
    """Catch-all for unexpected errors: log the traceback, show a generic page."""
    app.logger.exception("Unhandled exception")
    return render_template(
        "error.html", code=500, heading="Virhe", text=ERROR_TEXTS[500]), 500


@app.template_filter()
def show_lines(content):
    """Jinja filter to safely show message '\n' as <br />"""
    content = str(markupsafe.escape(content))
    content = content.replace("\n", "<br />")
    return markupsafe.Markup(content)

@app.template_filter()
def show_limited_lines(content):
    """Jinja filter to safely show message '\n' as <br />"""
    content = str(markupsafe.escape(content))
    if content.count("\n") > 3:
        content = "\n".join(content.split("\n", 3)[:3]) + "\n..."
    content = content.replace("\n", "<br />")
    return markupsafe.Markup(content)

@app.route("/")
def index():
    """Front page: events with paging and sorting."""
    sort = pick_sort()
    result_events, latest_messages, event_tag_tagname, viewings, page, total_pages = search_in_db(
        sort=sort, page=pick_page())
    tags = get_tags()
    return render_template("index.html",
                           tags=tags, result_events=result_events, latest_messages=latest_messages,
                           event_tag_tagname=event_tag_tagname, viewings=viewings, sort=sort,
                           page=page, total_pages=total_pages, filled={})


@app.route("/search", methods=["GET"])
def search():
    """/search: filter events by the form's criteria."""
    movie = request.args.get("movie", "").strip()
    location = request.args.get("location", "").strip()
    showtime_from = request.args.get("showtime_from", "").strip()
    showtime_to = request.args.get("showtime_to", "").strip()
    user = request.args.get("user", "").strip()
    message = request.args.get("message", "").strip()
    used_tags = request.args.getlist("tags")
    sort = pick_sort()
    result_events, latest_messages, event_tag_tagname, viewings, page, total_pages = search_in_db(
        movie, location, showtime_from, showtime_to,
        user, message, used_tags, sort=sort, page=pick_page())
    tags = get_tags()
    # Refill the search form with the arguments that were used.
    filled = {"movie": movie, "location": location, "showtime_from": showtime_from,
              "showtime_to": showtime_to, "user": user, "message": message,
              "tags": used_tags}
    return render_template("index.html",
                           tags=tags, result_events=result_events, latest_messages=latest_messages,
                           event_tag_tagname=event_tag_tagname, viewings=viewings, sort=sort,
                           page=page, total_pages=total_pages, filled=filled)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log in, or show the login form on GET."""
    if request.method == "GET":
        return render_template("login.html", filled={})

    username = request.form["username"]
    password = request.form["password"]

    user = search_user_and_password(username)
    if not user:
        flash("Virhe: Väärä tunnus tai salasana", "error")
        filled = {"username": username}
        return render_template("login.html", filled=filled)

    if check_password_hash(user["password_hash"], password):
        session["username"] = username
        session["user_id"] = user["id"]
        session["csrf_token"] = secrets.token_hex(16)
        flash("Kirjauduit sisään")
        # Return the user to the page that required login, when safe.
        next_url = session.pop("next", None)
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect("/")
    else:
        flash("Virhe: Väärä tunnus tai salasana", "error")
        filled = {"username": username}
        return render_template("login.html", filled=filled)


@app.route("/logout")
def logout():
    """Clear the session and return to the front page."""
    del session["username"]
    del session["user_id"]
    del session["csrf_token"]
    flash("Kirjauduit ulos")
    return redirect("/")


@app.route("/signup")
def signup():
    """Show the signup form."""
    return render_template("signup.html", filled={})


@app.route("/create/user", methods=["POST"])
def create_user():
    """Create a new user account after validating the form."""
    username = request.form["username"].strip()
    password1 = request.form["password1"]
    password2 = request.form["password2"]
    username_validation = utils.validate_string(username, MAX_USERNAME_LENGTH)
    if not username_validation["valid"]:
        flash(
            f"Virhe: Tunnus ei kelpaa: {username_validation["errors"]}", "error")
        filled = {"username": username}
        return render_template("signup.html", filled=filled)
    if not all(ch.isalnum() or ch in USERNAME_EXTRA_CHARS for ch in username):
        flash(f"Virhe: Tunnuksessa kelpaavat vain {USERNAME_CHARS_TEXT}", "error")
        filled = {"username": username}
        return render_template("signup.html", filled=filled)
    password_validation = utils.validate_string(
        password1, MAX_PASSWORD_LENGTH, min_length=MIN_PASSWORD_LENGTH)
    if not password_validation["valid"]:
        flash(
            f"Virhe: Salasana ei kelpaa: {password_validation["errors"]}", "error")
        filled = {"username": username}
        return render_template("signup.html", filled=filled)
    if password1 != password2:
        flash("Virhe: Salasanat eivät ole samat", "error")
        filled = {"username": username}
        return render_template("signup.html", filled=filled)
    password_hash = generate_password_hash(password1)
    try:
        create_user_in_db(username, password_hash)
    except sqlite3.IntegrityError:
        flash("Virhe: Tunnus on jo valittu", "error")
        filled = {"username": username}
        return render_template("signup.html", filled=filled)

    flash("Tunnus luotu. Voit kirjautua sisään.")
    return redirect("/login")


@app.route("/profile/<int:user_id>", methods=["GET"])
def profile(user_id):
    """A user's profile: their events (paged, sortable) and messages."""
    users = get_usernames_for([user_id])
    if not users:
        abort(404)
    username = users[0]["username"]
    sort = pick_sort()
    result_events, page, total_pages, total_events = get_events_seen_by(
        user_id, sort, page=pick_page())
    event_ids = [event["id"] for event in result_events]
    event_tag_tagname = get_tags_for(event_ids) if event_ids else []
    viewings = get_viewings_for(event_ids) if event_ids else []
    user_messages = get_messages_by_user(user_id)
    return render_template("profile.html",
                           username=username, user_id=user_id, result_events=result_events,
                           event_tag_tagname=event_tag_tagname, viewings=viewings,
                           user_messages=user_messages, sort=sort, page=page,
                           total_pages=total_pages, total_events=total_events)


@app.route("/event/<int:event_id>/see", methods=["POST"])
@login_required
def add_event_viewing(event_id):
    """Mark the session user as having seen the event."""
    check_csrf()
    if get_event(event_id):
        add_viewing(event_id, session["user_id"])
    return redirect(f"/event/{event_id}")


@app.route("/event/<int:event_id>/unsee", methods=["POST"])
@login_required
def remove_event_viewing(event_id):
    """Remove the session user's viewing of the event."""
    check_csrf()
    remove_viewing(event_id, session["user_id"])
    return redirect(f"/event/{event_id}")


@app.route("/event/<int:event_id>", methods=["GET"])
def show_event(event_id):
    """/event/<id>: event details with tags, viewings and messages."""
    event = get_event(event_id)
    if not event:
        abort(404)
    row = event[0]
    movie, location, showtime = row["movie"], row["location"], row["showtime"]
    event_tags = get_event_tags_with_counts(event_id, session.get("user_id"))
    comments = get_messages_for_event(event_id)
    viewings = get_viewings_for([event_id])
    my_viewing = any(s["user_id"] == session.get("user_id") for s in viewings)
    all_tags = get_tags()
    can_edit = "user_id" in session and can_user_modify(
        event_id, session["user_id"])
    return render_template("event.html", event_id=event_id, movie=movie, location=location,
                           showtime=showtime, event_tags=event_tags, comments=comments,
                           viewings=viewings, my_viewing=my_viewing, all_tags=all_tags,
                           can_edit=can_edit)


def _split_users_by_viewing(users, viewing_ids):
    """All users split into those with a viewing and those without."""
    ids = set(viewing_ids)
    viewing_users = [u for u in users if u["id"] in ids]
    users_without_viewing = [u for u in users if u["id"] not in ids]
    return viewing_users, users_without_viewing


@app.route("/event/<int:event_id>/edit", methods=["GET"])
@login_required
def edit_event_form(event_id):
    """Show the edit form for an event the user may still modify."""
    event = get_event(event_id)
    if not event:
        abort(404)
    if not can_user_modify(event_id, session["user_id"]):
        flash(
            "Vain näytökseen alunperin merkitty käyttäjä "
            "voi muokata sitä viiden minuutin sisällä luomisesta.")
        return redirect(f"/event/{event_id}")
    viewing_users, users_without_viewing = _split_users_by_viewing(
        get_all_users(), get_viewing_user_ids(event_id))
    return render_template("edit.html",
                           event_id=event_id,
                           movie=event[0]["movie"],
                           location=event[0]["location"],
                           showtime=event[0]["showtime"],
                           viewing_users=viewing_users,
                           users_without_viewing=users_without_viewing,
                           errors=[])


@app.route("/event/<int:event_id>/edit", methods=["POST"])
@login_required
def edit_event(event_id):
    """Update an event and its viewings after validating the form."""
    check_csrf()
    if not get_event(event_id):
        abort(404)
    if not can_user_modify(event_id, session["user_id"]):
        flash("Muokkausaika on päättynyt tai sinulla ei ole siihen oikeutta.")
        return redirect(f"/event/{event_id}")
    movie = request.form["movie"].strip()
    location = request.form["location"].strip()
    showtime = request.form["showtime"].strip()
    kept = [int(u) for u in request.form.getlist("viewings")]
    errors = []
    if not movie:
        errors.append("nimi vaaditaan")
    else:
        movie_validation = utils.validate_string(movie, MAX_NAME_LENGTH)
        if not movie_validation["valid"]:
            errors.append(
                f"nimi ei täyttänyt vaatimuksia: {movie_validation["errors"]}")
    if not location:
        errors.append("sijainti vaaditaan")
    else:
        location_validation = utils.validate_string(location, MAX_NAME_LENGTH)
        if not location_validation["valid"]:
            errors.append(
                f"sijainti ei täyttänyt vaatimuksia: {location_validation["errors"]}")
    if not showtime:
        errors.append("näytösaika vaaditaan")
    else:
        showtime_validation = utils.validate_datetime(showtime)
        if not showtime_validation["valid"]:
            errors.append("näytösaika on virheellinen")
    if not kept:
        errors.append("valitse vähintään yksi käyttäjä näytökseen")
    if event_exists(movie, location, showtime, exclude_id=event_id):
        errors.append("tämä näytös on jo olemassa!")
    if errors:
        viewing_users, users_without_viewing = _split_users_by_viewing(
            get_all_users(), kept)
        return render_template("edit.html",
                               event_id=event_id,
                               movie=movie,
                               location=location,
                               showtime=showtime,
                               viewing_users=viewing_users,
                               users_without_viewing=users_without_viewing,
                               errors=errors)
    update_event(event_id, movie, location, showtime)
    for user_id in get_viewing_user_ids(event_id):
        if user_id not in kept:
            remove_viewing(event_id, user_id)
    flash(f"Muokkasit tapahtumaa {movie}")
    return redirect(f"/event/{event_id}")


@app.route("/event/<int:event_id>/add-viewer", methods=["POST"])
@login_required
def add_event_viewer(event_id):
    """Add another user's viewing to the event."""
    check_csrf()
    if not can_user_modify(event_id, session["user_id"]):
        flash("Muokkausaika on päättynyt tai sinulla ei ole siihen oikeutta.")
        return redirect(f"/event/{event_id}")
    user_id = request.form.get("user_id")
    if user_id:
        add_viewing(event_id, int(user_id))
    return redirect(f"/event/{event_id}/edit")


@app.route("/event/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event_route(event_id):
    """Delete the event and all its related rows."""
    check_csrf()
    event = get_event(event_id)
    if not event:
        abort(404)
    if not can_user_modify(event_id, session["user_id"]):
        flash("Muokkausaika on päättynyt tai sinulla ei ole siihen oikeutta.")
        return redirect(f"/event/{event_id}")
    movie_name = event[0]["movie"]
    delete_event_in_db(event_id)
    flash(f"Poistit tapahtuman {movie_name}")
    return redirect("/")


@app.route("/event/<int:event_id>/comment", methods=["POST"])
@login_required
def add_comment(event_id):
    """Add the session user's message to the event."""
    check_csrf()
    message = request.form["message"].strip()
    validation = utils.validate_string(message, MAX_MESSAGE_LENGTH)
    if not validation["valid"]:
        flash(f"Virhe: Viesti ei kelpaa: {validation["errors"]}", "error")
        return redirect(f"/event/{event_id}")
    add_message(event_id, session["user_id"], message)
    return redirect(f"/event/{event_id}")


@app.route("/event/<int:event_id>/message/<int:message_id>/edit", methods=["GET", "POST"])
@login_required
def edit_message(event_id, message_id):
    """Show the message edit form, or update the message on POST."""
    rows = get_message(message_id)
    if not rows or rows[0]["event_id"] != event_id:
        abort(404)
    if rows[0]["user_id"] != session["user_id"]:
        abort(403)
    if request.method == "POST":
        check_csrf()
        message = request.form["message"].strip()
        validation = utils.validate_string(message, MAX_MESSAGE_LENGTH)
        if not validation["valid"]:
            return render_template(
                "edit_message.html", event_id=event_id, message_id=message_id,
                message=request.form["message"], errors=validation["errors"])
        update_message(message_id, session["user_id"], message)
        flash("Muokkasit viestiä.")
        return redirect_after_message_change(event_id)
    return render_template("edit_message.html",
                           event_id=event_id, message_id=message_id,
                           message=rows[0]["message"], errors="",
                           next=request.args.get("next"))


@app.route("/event/<int:event_id>/message/<int:message_id>/delete", methods=["POST"])
@login_required
def delete_message_route(event_id, message_id):
    """Delete the session user's own message."""
    check_csrf()
    rows = get_message(message_id)
    if not rows or rows[0]["event_id"] != event_id:
        abort(404)
    if rows[0]["user_id"] != session["user_id"]:
        abort(403)
    delete_message(message_id, session["user_id"])
    flash("Poistit viestin.")
    return redirect_after_message_change(event_id)


@app.route("/event/<int:event_id>/tag", methods=["POST"])
@login_required
def add_event_tagging(event_id):
    """Add a tagging (existing or newly created tag) by the session user."""
    check_csrf()
    tag_id = request.form.get("tag_id")
    new_tag = request.form.get("new-tag", "")
    if new_tag:
        new_tag_validation = utils.validate_string(new_tag, MAX_TAG_LENGTH)
        if not new_tag_validation["valid"]:
            flash(
                f"Virhe: Uusi tagi ei kelpaa: {new_tag_validation["errors"]}", "error")
            return redirect(f"/event/{event_id}")
        tag_id = get_or_create_tag(new_tag.strip())
    if tag_id:
        add_tagging(int(tag_id), event_id, session["user_id"])
    return redirect(f"/event/{event_id}")


@app.route("/event/<int:event_id>/untag", methods=["POST"])
@login_required
def remove_event_tagging(event_id):
    """Remove the session user's own tagging of the event."""
    check_csrf()
    tag_id = request.form.get("tag_id")
    if tag_id:
        remove_tagging(int(tag_id), event_id, session["user_id"])
    return redirect(f"/event/{event_id}")


@app.route("/events/create", methods=["GET", "POST"])
@login_required
def create_event():
    """Show the create form on GET, or create the event on POST."""
    if request.method == "GET":
        users = get_other_users()
        tags = get_tags()
        return render_template("create_event.html",
                               users=users, tags=tags,
                               filled={"users": [], "tags": []}, errors=[])

    check_csrf()
    movie = request.form["movie"].strip()
    location = request.form["location"].strip()
    showtime = request.form["showtime"].strip()
    new_tag = request.form.get("new-tag", "")
    filled = {
        "movie": movie,
        "location": location,
        "showtime": showtime,
        "users": request.form.getlist("users"),
        "tags": request.form.getlist("tags"),
        "new-tag": new_tag,
    }
    errors = []
    if not movie:
        errors.append("nimi vaaditaan")
    else:
        movie_validation = utils.validate_string(movie, MAX_NAME_LENGTH)
        if not movie_validation["valid"]:
            errors.append(
                f"nimi ei täyttänyt vaatimuksia: {movie_validation["errors"]}")

    if not location:
        errors.append("sijainti vaaditaan")
    else:
        location_validation = utils.validate_string(location, MAX_NAME_LENGTH)
        if not location_validation["valid"]:
            errors.append(
                f"sijainti ei täyttänyt vaatimuksia: {location_validation["errors"]}")

    if not showtime:
        errors.append("näytösaika vaaditaan")
    else:
        showtime_validation = utils.validate_datetime(showtime)
        if not showtime_validation["valid"]:
            errors.append("näytösaika on virheellinen")

    if not request.form.getlist("users"):
        errors.append("valitse vähintään yksi muu käyttäjä näytökseen")

    if new_tag:
        new_tag_validation = utils.validate_string(new_tag, MAX_TAG_LENGTH)
        if not new_tag_validation["valid"]:
            errors.append(
                f"uusi tagi ei kelpaa: {new_tag_validation["errors"]}")

    if event_exists(movie, location, showtime):
        errors.append("tämä näytös on jo olemassa!")

    if errors:
        users = get_other_users()
        tags = get_tags()
        return render_template("create_event.html",
                               users=users, tags=tags, filled=filled, errors=errors)

    users = [session["user_id"]] + [int(u)
                                    for u in request.form.getlist("users")]
    # dedupe, keeping the creator (first) first
    users = list(dict.fromkeys(users))
    tags = [int(t) for t in request.form.getlist("tags")]
    add_event_in_db(movie, location, showtime, users, new_tag.strip(), tags)

    flash(f"Lisäsit elokuvan {movie}")

    return redirect("/")
