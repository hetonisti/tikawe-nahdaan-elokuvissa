"""CRUD and lookup functions for the Viewings table."""
import db
from utils import sql_placeholder


def get_viewings_for(event_ids):
    """Return the given events' viewings joined with attendee names."""
    placeholders = sql_placeholder(event_ids)
    sql = (
        "SELECT s.event_id, s.user_id, u.username "
        "FROM Viewings s LEFT JOIN Users u ON s.user_id=u.id "
        f"WHERE event_id IN ({placeholders})"
        )
    viewings = db.query(sql, event_ids)
    return viewings


def search_viewings(user_ids):
    """Return event ids viewed by any of the given users."""
    placeholders = sql_placeholder(user_ids)
    sql = f"SELECT event_id FROM Viewings WHERE user_id IN ({placeholders})"
    return db.query(sql, user_ids)


def add_viewing(event_id, user_id):
    """Mark a user as having seen an event, ignoring duplicates."""
    existing = db.query(
        "SELECT id FROM Viewings WHERE event_id = ? AND user_id = ?",
        [event_id, user_id])
    if existing:
        return  # already marked as seen
    sql = "INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)"
    return db.execute(sql, [event_id, user_id])


def remove_viewing(event_id, user_id):
    """Remove a user's viewing of an event."""
    sql = "DELETE FROM Viewings WHERE event_id = ? AND user_id = ?"
    return db.execute(sql, [event_id, user_id])


def get_viewing_user_ids(event_id):
    """Return ids of users who viewed the event."""
    sql = "SELECT user_id FROM Viewings WHERE event_id = ?"
    return [r["user_id"] for r in db.query(sql, [event_id])]
