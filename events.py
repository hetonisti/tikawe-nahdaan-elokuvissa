"""CRUD and search functions for the Events table,
plus the cross-table event search orchestration."""
import datetime as dt
from sqlite3 import DatabaseError

import db
import messages
import viewings as viewings_table
import tags as tags_table
from utils import sql_placeholder

# Whitelisted ORDER BY clauses for the sort selector on the front page.
SORT_ORDERS = {
    "showtime_asc": "showtime ASC, id ASC",
    "showtime_desc": "showtime DESC, id DESC",
    "added_desc": "id DESC",
    "movie": "movie COLLATE NOCASE ASC, showtime ASC",
    "movie_desc": "movie COLLATE NOCASE DESC, showtime DESC",
}
DEFAULT_SORT = "added_desc"


def sort_order(sort):
    """Return the whitelisted ORDER BY clause for a sort key."""
    return SORT_ORDERS.get(sort, SORT_ORDERS[DEFAULT_SORT])


def get_event(event_id):
    """Return one event by id."""
    sql = "SELECT id, movie, location, showtime FROM Events WHERE id = ?"
    return db.query(sql, [event_id])


def get_events_seen_by(user_id, sort=DEFAULT_SORT, page=1, per_page=24):
    """Return a user's events with paging: (rows, page, total_pages, total)."""
    where = "WHERE id IN (SELECT event_id FROM Viewings WHERE user_id = ?)"
    total = db.query(f"SELECT COUNT(*) FROM Events {where}", [user_id])[0][0]
    total_pages = max(1, -(-total // per_page))
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page
    rows = db.query(
        f"""SELECT id, movie, location, showtime
        FROM Events {where}
        ORDER BY {sort_order(sort)} LIMIT ? OFFSET ?""",
        [user_id, per_page, offset])
    return rows, page, total_pages, total


def search_conditions(criteria):
    """WHERE conditions for the event search.

    criteria is a dict with optional keys movie, location, showtime_from,
    showtime_to, user and message, and tags as a list. Filters AND
    together. The user filter is an IN-subquery, so it stays correct and
    fast even when it matches hundreds of thousands of events; an active
    filter that matches nothing yields an empty subquery, and thus zero
    results.
    """
    movie = criteria.get("movie", "")
    location = criteria.get("location", "")
    showtime_from = criteria.get("showtime_from", "")
    showtime_to = criteria.get("showtime_to", "")
    user = criteria.get("user", "")
    message = criteria.get("message", "")
    tags = criteria.get("tags", [])
    conditions = []
    params = []

    if user:
        conditions.append(
            "id IN (SELECT event_id FROM Viewings WHERE user_id IN "
            "(SELECT id FROM Users WHERE username LIKE ?))")
        params.append(f"%{user}%")

    if message:
        conditions.append(
            "id IN (SELECT event_id FROM Messages WHERE message LIKE ?)")
        params.append(f"%{message}%")

    if tags:
        tags = [int(tag_id) for tag_id in tags]
        placeholders = sql_placeholder(tags)
        conditions.append(
            "id IN (SELECT event_id FROM Taggings "
            f"WHERE tag_id IN ({placeholders}) "
            "GROUP BY event_id "
            f"HAVING COUNT(DISTINCT tag_id) = {len(tags)})")
        params.extend(tags)

    if movie:
        conditions.append("movie LIKE ?")
        params.append(f"%{movie}%")

    if location:
        conditions.append("location LIKE ?")
        params.append(f"%{location}%")

    if showtime_from and showtime_to:
        conditions.append("showtime BETWEEN ? AND ?")
        params.extend([showtime_from, showtime_to])
    elif showtime_from or showtime_to:
        raise ValueError("Anna aikavälille sekä alku- että loppuaika.")

    return conditions, params


def event_exists(movie, location, showtime, exclude_id=None):
    """True if an event with the exact same movie, location and showtime exists.
    exclude_id omits one event from the check (used when editing that event)."""
    sql = """SELECT 1 FROM Events
             WHERE movie = ? AND location = ? AND showtime = ?"""
    params = [movie, location, showtime]
    if exclude_id is not None:
        sql += " AND id != ?"
        params.append(exclude_id)
    return bool(db.query(sql, params))


def add_event(form, creator_id):
    """Create an event with its Viewings, Taggings and Can_modify_event rows
    in one transaction.

    form is the submitted create-event dict (see the /events/create
    route): movie, location and showtime as strings, users and tags as
    string lists, new-tag as an optional string. The creator is always
    added first as a viewer with modify rights; duplicate participants
    after them are dropped.
    """
    user_ids = list(dict.fromkeys(
        [creator_id] + [int(u) for u in form["users"]]))
    tags = [int(t) for t in form["tags"]]
    created_on = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    with db.transaction() as con:
        result = con.execute(
            "INSERT INTO Events (movie, location, showtime, created_on) VALUES (?, ?, ?, ?)",
            [form["movie"], form["location"], form["showtime"], created_on])
        event_id = result.lastrowid

        new_tag = form.get("new-tag", "").strip()
        if new_tag:
            result = con.execute(
                "INSERT INTO Tags (tag) VALUES (?)", [new_tag])
            if result.lastrowid is None:
                raise DatabaseError("INSERT did not return a row id")
            tags.append(result.lastrowid)

        for user_id in user_ids:
            con.execute("INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)",
                        [event_id, user_id])
            con.execute("INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
                        [event_id, user_id])
        for tag_id in tags:
            con.execute("INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
                        [tag_id, event_id, user_ids[0]])

    return event_id


def search(criteria, sort=DEFAULT_SORT, page=1, per_page=24):
    """Filter events by the given criteria dict, page results, and load
    tags, viewings and latest messages."""
    conditions, params = search_conditions(criteria)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""

    total = db.query(
        f"SELECT COUNT(*) AS total FROM Events{where}", params)[0]["total"]
    total_pages = max(1, -(-total // per_page))
    page = max(1, min(page, total_pages))

    result_events = db.query(  # event_id, movie, location, showtime
        f"SELECT id, movie, location, showtime FROM Events{where} "
        f"ORDER BY {sort_order(sort)} LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page])

    result_event_ids = [i["id"] for i in result_events]

    latest_messages = messages.get_latest_messages_for(result_event_ids)
    event_tag_tagname = tags_table.get_tags_for(result_event_ids)
    viewings = viewings_table.get_viewings_for(result_event_ids)

    return result_events, latest_messages, event_tag_tagname, viewings, page, total_pages


def can_user_modify(event_id, user_id):
    """True if user_id has modify rights for the event, can_be_modified is still 1,
    and less than five minutes has passed since created_on."""
    rows = db.query(
        "SELECT e.can_be_modified, e.created_on FROM Events e "
        "JOIN Can_modify_event c ON c.event_id = e.id "
        "WHERE e.id = ? AND c.user_id = ?", [event_id, user_id])
    if not rows or rows[0]["can_be_modified"] != 1:
        return False
    try:
        created = dt.datetime.strptime(
            rows[0]["created_on"], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return False
    return dt.datetime.now() - created <= dt.timedelta(minutes=5)


def update_event(event_id, movie, location, showtime):
    """Update an event's movie, location and showtime."""
    sql = "UPDATE Events SET movie = ?, location = ?, showtime = ? WHERE id = ?"
    return db.execute(sql, [movie, location, showtime, event_id])


def delete_event(event_id):
    """Delete an event and every row referencing it."""
    with db.transaction() as con:
        con.execute("DELETE FROM Taggings WHERE event_id = ?", [event_id])
        con.execute("DELETE FROM Viewings WHERE event_id = ?", [event_id])
        con.execute(
            "DELETE FROM Can_modify_event WHERE event_id = ?", [event_id])
        con.execute("DELETE FROM Messages WHERE event_id = ?", [event_id])
        con.execute("DELETE FROM Events WHERE id = ?", [event_id])
