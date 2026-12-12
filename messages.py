"""CRUD and lookup functions for the Messages table."""
import datetime as dt
import db
from utils import sql_placeholder


def search_messages(message_fragment):
    """Return event ids whose messages contain the fragment."""
    sql = "SELECT event_id FROM Messages WHERE message LIKE ?"
    return db.query(sql, [f"%{message_fragment}%"])


def get_latest_messages_for(event_ids):
    """Return the newest message per event id, with author names."""
    placeholders = sql_placeholder(event_ids)
    sql = f"""
        WITH ranked AS (
            SELECT id, event_id, user_id, created_on, message,
                   ROW_NUMBER() OVER (
                       PARTITION BY event_id
                       ORDER BY id DESC
                   ) AS rn
            FROM Messages
            WHERE event_id IN ({placeholders})
        )
        SELECT m.id, m.event_id, m.user_id, u.username, m.created_on, m.message
        FROM ranked m LEFT JOIN Users u ON m.user_id=u.id
        WHERE rn = 1
        ORDER BY created_on DESC, m.id DESC
    """
    return db.query(sql, event_ids)


def get_messages_for_event(event_id):
    """Return an event's messages, newest first, with author names."""
    sql = """
        SELECT m.id, m.event_id, m.user_id, u.username, m.created_on, m.message
        FROM Messages m
        LEFT JOIN Users u ON u.id = m.user_id
        WHERE m.event_id = ?
        ORDER BY m.created_on DESC, m.id DESC
    """
    return db.query(sql, [event_id])


def get_messages_by_user(user_id):
    """Return a user's messages with their events' movie titles."""
    sql = """
        SELECT m.id, m.event_id, m.user_id, u.username, m.created_on, m.message, e.movie
        FROM Messages m
        LEFT JOIN Users u ON u.id = m.user_id
        LEFT JOIN Events e ON e.id = m.event_id
        WHERE m.user_id = ?
        ORDER BY m.created_on DESC, m.id DESC
    """
    return db.query(sql, [user_id])


def add_message(event_id, user_id, message):
    """Add a message by a user to an event, timestamped now."""
    created_on = dt.datetime.now().strftime("%Y-%m-%dT%H%M")
    sql = "INSERT INTO Messages (event_id, user_id, created_on, message) VALUES (?, ?, ?, ?)"
    return db.execute(sql, [event_id, user_id, created_on, message])


def get_message(message_id):
    """Return one message by id."""
    sql = "SELECT id, event_id, user_id, message FROM Messages WHERE id = ?"
    return db.query(sql, [message_id])


def update_message(message_id, user_id, message):
    """Edit a message. The user_id in the WHERE clause makes the update
    a no-op unless the session user owns the message."""
    sql = "UPDATE Messages SET message = ? WHERE id = ? AND user_id = ?"
    return db.execute(sql, [message, message_id, user_id])


def delete_message(message_id, user_id):
    """Delete a message. The user_id in the WHERE clause makes the delete
    a no-op unless the session user owns the message."""
    sql = "DELETE FROM Messages WHERE id = ? AND user_id = ?"
    return db.execute(sql, [message_id, user_id])
