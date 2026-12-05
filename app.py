import sqlite3
import config
import datetime as dt
from flask import Flask
from flask import abort, flash, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
import secrets
from events import (
    add_event as add_event_in_db,
    get_event,
    get_events_seen_by,
    search as search_in_db,  # cross-table search orchestration
)
from messages import add_message, get_messages_by_user, get_messages_for_event
from viewings import add_viewing, get_viewings_for, remove_viewing
from tags import add_tagging, get_event_tags_with_counts, get_or_create_tag, get_tags, get_tags_for, remove_tagging
from users import (
    create_user as create_user_in_db,  # app.py has its own create_user route function
    get_other_users,
    get_usernames_for,
    search_user_and_password,
)

app = Flask(__name__)
app.secret_key = config.secret_key

def check_csrf():
    if request.form["csrf_token"] != session["csrf_token"]:
        abort(403)

@app.route("/")
def index():
    result_events, latest_messages, event_tag_tagname, viewings = search_in_db()
    tags = get_tags()
    return render_template("index.html", tags=tags, result_events=result_events, latest_messages=latest_messages, event_tag_tagname=event_tag_tagname, viewings=viewings)

@app.route("/search", methods=["GET"])
def search():
    movie = request.args.get("movie", "").strip()
    location = request.args.get("location", "").strip()
    showtime_from = request.args.get("showtime_from", "").strip()
    showtime_to = request.args.get("showtime_to", "").strip()
    user = request.args.get("user", "").strip()
    message = request.args.get("message", "").strip()
    tags = request.args.getlist("tags")
    result_events, latest_messages, event_tag_tagname, viewings = search_in_db(movie, location, showtime_from, showtime_to, user, message, tags)
    tags = get_tags()
    return render_template("index.html", tags=tags, result_events=result_events, latest_messages=latest_messages, event_tag_tagname=event_tag_tagname, viewings=viewings)



@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    username = request.form["username"]
    password = request.form["password"]

    
    user_id, password_hash = search_user_and_password(username)

    if check_password_hash(password_hash, password):
        session["username"] = username
        session["user_id"] = user_id
        session["csrf_token"] = secrets.token_hex(16)
        flash("Kirjauduit sisään")
        return redirect("/")
    else:
        flash("VIRHE: Väärä tunnus tai salasana", "error")
        return redirect("/login")

@app.route("/logout")
def logout():
    del session["username"]
    del session["user_id"]
    del session["csrf_token"]
    flash("Kirjauduit ulos")
    return redirect("/")

@app.route("/signup")
def signup():
    return render_template("signup.html")

@app.route("/create/user", methods=["POST"])
def create_user():
    username = request.form["username"]
    password1 = request.form["password1"]
    password2 = request.form["password2"]
    if password1 != password2:
        flash("VIRHE: Salasanat eivät ole samat")
        return redirect("signup")
    password_hash = generate_password_hash(password1)
    try:
        create_user_in_db(username, password_hash)
    except sqlite3.IntegrityError:
        flash("VIRHE: Tunnus on jo valittu")
        return redirect("/signup")

    flash("Tunnus luotu. Voit kirjautua sisään.")
    return redirect("/login")

@app.route("/profile/<int:user_id>", methods=["GET"])
def profile(user_id):
    users = get_usernames_for([user_id])
    if not users:
        abort(404)
    username = users[0][1]
    result_events = get_events_seen_by(user_id)
    event_ids = [event[0] for event in result_events]
    event_tag_tagname = get_tags_for(event_ids) if event_ids else []
    viewings = get_viewings_for(event_ids) if event_ids else []
    user_messages = get_messages_by_user(user_id)
    return render_template("profile.html", username=username, result_events=result_events, event_tag_tagname=event_tag_tagname, viewings=viewings, user_messages=user_messages)

@app.route("/event/<int:event_id>/see", methods=["POST"])
def add_event_viewing(event_id):
    if "user_id" not in session:
        return redirect("/login")
    check_csrf()
    if get_event(event_id):
        add_viewing(event_id, session["user_id"])
    return redirect(f"/event/{event_id}")

@app.route("/event/<int:event_id>/unsee", methods=["POST"])
def remove_event_viewing(event_id):
    if "user_id" not in session:
        return redirect("/login")
    check_csrf()
    remove_viewing(event_id, session["user_id"])
    return redirect(f"/event/{event_id}")

@app.route("/event/<int:event_id>", methods=["GET"])
def event(event_id):
    event = get_event(event_id)
    if not event:
        abort(404)
    movie, location, showtime = event[0][1], event[0][2], event[0][3]
    event_tags = get_event_tags_with_counts(event_id, session.get("user_id"))
    comments = get_messages_for_event(event_id)
    viewings = get_viewings_for([event_id])
    my_viewing = any(s[1] == session.get("user_id") for s in viewings)
    all_tags = get_tags()
    return render_template("event.html", event_id=event_id, movie=movie, location=location,
                           showtime=showtime, event_tags=event_tags, comments=comments,
                           viewings=viewings, my_viewing=my_viewing, all_tags=all_tags)

@app.route("/event/<int:event_id>/comment", methods=["POST"])
def add_comment(event_id):
    if "user_id" not in session:
        return redirect("/login")
    check_csrf()
    message = request.form["message"].strip()
    if message:
        add_message(event_id, session["user_id"], message)
    return redirect(f"/event/{event_id}")

@app.route("/event/<int:event_id>/tag", methods=["POST"])
def add_event_tagging(event_id):
    if "user_id" not in session:
        return redirect("/login")
    check_csrf()
    tag_id = request.form.get("tag_id")
    new_tag = request.form.get("new-tag", "").strip()
    if new_tag:
        tag_id = get_or_create_tag(new_tag)
    if tag_id:
        add_tagging(int(tag_id), event_id, session["user_id"])
    return redirect(f"/event/{event_id}")

@app.route("/event/<int:event_id>/untag", methods=["POST"])
def remove_event_tagging(event_id):
    if "user_id" not in session:
        return redirect("/login")
    check_csrf()
    tag_id = request.form.get("tag_id")
    if tag_id:
        remove_tagging(int(tag_id), event_id, session["user_id"])
    return redirect(f"/event/{event_id}")

@app.route("/events/create", methods=["GET", "POST"])
def create():
    if request.method=="GET":
        users = get_other_users()
        tags = get_tags()
        result_events, latest_messages, event_tag_tagname, viewings = search_in_db()
        return render_template("create_event.html", users=users, tags=tags, result_events=result_events, latest_messages=latest_messages, event_tag_tagname=event_tag_tagname, viewings=viewings)

    check_csrf()
    movie = request.form["movie"].strip()
    location = request.form["location"].strip()
    showtime = request.form["showtime"].strip()
    users = [session["user_id"]] + [int(u) for u in request.form.getlist("users")]
    users = list(dict.fromkeys(users))  # dedupe, keeping the creator (first) first
    tags = [int(t) for t in request.form.getlist("tags")]
    new_tag = request.form["new-tag"].strip()
    add_event_in_db(movie, location, showtime, users, new_tag, tags)

    flash(f"Lisäsit elokuvan {movie}")

    return redirect("/")