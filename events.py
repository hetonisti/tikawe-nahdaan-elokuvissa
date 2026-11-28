import db
from utils import sql_placeholder

def get_event(event_id):
    sql = "SELECT id, movie, location, showtime FROM Events WHERE id = ?"
    return db.query(sql, [event_id])

def get_events():
    sql = "SELECT id, movie, location, showtime FROM Events"
    return db.query(sql)

def get_events_seen_by(user_id):
    sql = """
        SELECT e.id, e.movie, e.location, e.showtime
        FROM Events e
        JOIN Seeings s ON s.event_id = e.id
        WHERE s.user_id = ?
        ORDER BY e.showtime DESC
    """
    return db.query(sql, [user_id])

def search_events(movie=None, location=None,
                  showtime_from=None, showtime_to=None, event_ids_from_messages_and_tags=[]):
    conditions = []
    params = []

    if event_ids_from_messages_and_tags:
        placeholders = sql_placeholder(event_ids_from_messages_and_tags)
        conditions.append(f"id IN ({placeholders})")
        params.extend(event_ids_from_messages_and_tags)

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

    sql = "SELECT id, movie, location, showtime FROM Events"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return db.query(sql, params)
