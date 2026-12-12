"""CRUD and lookup functions for the Tags and Taggings tables."""
import db
from utils import sql_placeholder


def get_tags():
    """Return all tags, alphabetically (case-insensitive)."""
    sql_tags = "SELECT id, tag FROM Tags ORDER BY tag COLLATE NOCASE"
    return db.query(sql_tags)


def get_or_create_tag(tag_name):
    """Return the id of an existing tag by name, or create it and return the new id."""
    existing = db.query("SELECT id FROM Tags WHERE tag = ?", [tag_name])
    if existing:
        return existing[0]["id"]
    con = db.get_connection()
    tag_id = con.execute("INSERT INTO Tags (tag) VALUES (?)", [
                         tag_name]).lastrowid
    con.commit()
    con.close()
    return tag_id


def get_tag_names_for(tag_ids):
    """Return id and name of each tag in tag_ids."""
    placeholders = sql_placeholder(tag_ids)
    sql = f"SELECT id, tag FROM Tags WHERE id IN ({placeholders})"
    return db.query(sql, tag_ids)


def get_tags_for(event_ids):
    """Return the given events' taggings joined with tag names."""
    placeholders = sql_placeholder(event_ids)
    sql = (
        "SELECT t.event_id, t.tag_id, x.tag "
        "FROM Taggings t "
        "LEFT JOIN Tags x ON t.tag_id = x.id "
        f"WHERE event_id IN ({placeholders})"
    )
    taggings = db.query(sql, event_ids)
    return taggings


def search_taggings(tag_ids):
    """Return event ids tagged with any of the given tag ids."""
    tag_ids = [int(tag_id) for tag_id in tag_ids]
    placeholders = sql_placeholder(tag_ids)
    sql = f"SELECT event_id FROM Taggings WHERE tag_id IN ({placeholders})"
    return db.query(sql, tag_ids)


def get_event_tags_with_counts(event_id, user_id):
    """Return an event's tags with use counts and whether the session user has tagged it."""
    sql = """
        SELECT t.tag_id, x.tag,
               COUNT(DISTINCT t.user_id) AS uses,
               SUM(CASE WHEN t.user_id = ? THEN 1 ELSE 0 END) AS mine
        FROM Taggings t
        LEFT JOIN Tags x ON x.id = t.tag_id
        WHERE t.event_id = ?
        GROUP BY t.tag_id, x.tag
        ORDER BY x.tag
    """
    return db.query(sql, [user_id, event_id])


def add_tagging(tag_id, event_id, user_id):
    """Tag an event by a user, ignoring duplicates."""
    existing = db.query(
        "SELECT id FROM Taggings WHERE tag_id = ? AND event_id = ? AND user_id = ?",
        [tag_id, event_id, user_id])
    if existing:
        return  # already tagged by this user
    sql = "INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)"
    return db.execute(sql, [tag_id, event_id, user_id])


def remove_tagging(tag_id, event_id, user_id):
    """Remove a user's tagging of an event."""
    sql = "DELETE FROM Taggings WHERE tag_id = ? AND event_id = ? AND user_id = ?"
    return db.execute(sql, [tag_id, event_id, user_id])
