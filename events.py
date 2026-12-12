"""CRUD and search functions for the Events table,
plus the cross-table event search orchestration."""
import datetime as dt

import db
import messages
import users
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


def get_events(sort=DEFAULT_SORT):
    """Return all events, newest first."""
    sql = f"SELECT id, movie, location, showtime FROM Events ORDER BY {sort_order(sort)}"
    return db.query(sql)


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


def search_conditions(movie=None, location=None,
                      showtime_from=None, showtime_to=None,
                      user_event_ids=None, message_event_ids=None, tag_event_ids=None):
    """WHERE conditions for the event search. Each id list is an active
    filter: None means the filter is unused, an empty list means it was
    used but matched nothing (which must yield zero results, not all)."""
    conditions = []
    params = []

    for event_ids in (user_event_ids, message_event_ids, tag_event_ids):
        if event_ids is None:
            continue
        if event_ids:
            placeholders = sql_placeholder(event_ids)
            conditions.append(f"id IN ({placeholders})")
            params.extend(event_ids)
        else:
            conditions.append("0 = 1")  # filter active, no matches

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


def add_event(movie, location, showtime, users_raw, new_tag, tags_raw=None):
    """Create an event and its Viewings, Taggings and Can_modify_event rows
    in one transaction. Form-derived ids arrive as strings."""
    user_ids = [int(u) for u in users_raw]
    tags = [int(t) for t in tags_raw] if tags_raw else []
    created_on = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    with db.transaction() as con:
        result = con.execute(
            "INSERT INTO Events (movie, location, showtime, created_on) VALUES (?, ?, ?, ?)",
            [movie, location, showtime, created_on])
        event_id = result.lastrowid

        if new_tag:
            new_tag_id = con.execute(
                "INSERT INTO Tags (tag) VALUES (?)", [new_tag]).lastrowid
            tags.append(new_tag_id)

        for user_id in user_ids:
            con.execute("INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)",
                        [event_id, user_id])
            con.execute("INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
                        [event_id, user_id])
        for tag_id in tags:
            con.execute("INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
                        [tag_id, event_id, user_ids[0]])

    return event_id


def search(
        movie=None, location=None, showtime_from=None, showtime_to=None, user=None,
        message=None, tags=None, user_id=None, sort=DEFAULT_SORT, page=1, per_page=24):
    # Each id-based filter is kept separate so they AND together, and so
    # "filter active but matched nothing" stays distinguishable from
    # "filter not used" in search_conditions.
    """Filter events by all criteria, page results, and load tags, viewings and latest messages."""
    user_event_ids = message_event_ids = tag_event_ids = None

    user_ids = []
    if user:
        user_ids += [r["id"] for r in users.search_user_by_name_fragment(user)]
    if user_id:
        user_ids.append(user_id)
    if user_ids:
        user_event_ids = [r["event_id"]
                          for r in viewings_table.search_viewings(user_ids)]
    elif user:
        # A user fragment that matches no one must yield zero results.
        user_event_ids = []

    if message:
        message_event_ids = [r["event_id"]
                             for r in messages.search_messages(message)]

    if tags:
        tag_event_ids = [r["event_id"]
                         for r in tags_table.search_taggings(tags)]

    conditions, params = search_conditions(movie, location, showtime_from, showtime_to,
                                           user_event_ids, message_event_ids, tag_event_ids)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    order = sort_order(sort)

    total = db.query(
        f"SELECT COUNT(*) AS total FROM Events{where}", params)[0]["total"]
    total_pages = max(1, -(-total // per_page))
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    result_events = db.query(  # event_id, movie, location, showtime
        f"SELECT id, movie, location, showtime FROM Events{where} "
        f"ORDER BY {order} LIMIT ? OFFSET ?",
        params + [per_page, offset])

    result_event_ids = [i["id"] for i in result_events]

    latest_messages = messages.get_latest_messages_for(
        result_event_ids)  # event_id, message, user_id
    event_tag_tagname = tags_table.get_tags_for(
        result_event_ids)  # event_id, tag_id, tag
    viewings = viewings_table.get_viewings_for(result_event_ids)

    return result_events, latest_messages, event_tag_tagname, viewings, page, total_pages


def can_user_modify(event_id, user_id):
    """True if user_id has modify rights for the event, can_modify is still 1,
    and less than five minutes has passed since created_on."""
    rows = db.query(
        "SELECT e.can_modify, e.created_on FROM Events e "
        "JOIN Can_modify_event c ON c.event_id = e.id "
        "WHERE e.id = ? AND c.user_id = ?", [event_id, user_id])
    if not rows or rows[0]["can_modify"] != 1:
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
