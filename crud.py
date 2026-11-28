import datetime as dt
import db
from flask import session
from utils import sql_placeholder

def create_user(username, password_hash):
    sql = "INSERT INTO Users (username, password_hash) VALUES (?,?)"
    return db.execute(sql, [username, password_hash])

def search_user_and_password(username):
    sql = "SELECT id, password_hash FROM Users WHERE username = ?"
    return db.query(sql, [username])[0]

def search_user_by_name_fragment(username_fragment):
    sql = "SELECT id FROM Users WHERE username LIKE ?"
    return db.query(sql, [f"%{username_fragment}%"])

def get_usernames_for(user_ids):
    placeholders = sql_placeholder(user_ids)
    sql = f"SELECT DISTINCT id, username FROM Users WHERE id IN ({placeholders})"
    return db.query(sql, user_ids)

def get_other_users():
    sql_users = "SELECT id, username FROM Users"
    users = db.query(sql_users)
    if session["user_id"]:
        my_id_at = [u[0] for u in users].index(session["user_id"])
        users.pop(my_id_at)
    return users

def get_tags():
    sql_tags = "SELECT id, tag FROM Tags"
    tags = db.query(sql_tags)
    return tags

def get_tag_names_for(tag_ids):
    placeholders = sql_placeholder(tag_ids)
    sql = f"SELECT id, tag FROM Tags WHERE id IN ({placeholders})"
    return db.query(sql, tag_ids)

def get_messages():
    sql = "SELECT id, event_id, user_id, created_on, message FROM Messages"
    return db.query(sql)

def search_messages(message_fragment):
    sql = "SELECT event_id FROM Messages WHERE message LIKE ?"
    return db.query(sql, [f"%{message_fragment}%"])

def get_latest_messages_for(event_ids):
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

def get_taggings():
    sql = "SELECT id, tag_id, event_id, user_id FROM Taggings"
    return db.query(sql)

def get_tags_for(event_ids):
    placeholders = sql_placeholder(event_ids)
    sql = f"SELECT t.event_id, t.tag_id, x.tag FROM Taggings t LEFT JOIN Tags x ON t.tag_id=x.id WHERE event_id IN ({placeholders})"
    taggings = db.query(sql, event_ids)
    return taggings

def search_taggings(tag_ids):
    placeholders = sql_placeholder(tag_ids)
    sql = f"SELECT event_id FROM Taggings WHERE id IN ({placeholders})"
    return db.query(sql, tag_ids)

def get_seeings():
    sql = "SELECT id, event_id, user_id FROM Seeings"
    return db.query(sql)

def get_seeings_for(event_ids):
    placeholders = sql_placeholder(event_ids)
    sql = f"SELECT s.event_id, s.user_id, u.username FROM Seeings s LEFT JOIN Users u ON s.user_id=u.id WHERE event_id IN ({placeholders})"
    seeings = db.query(sql, event_ids)
    return seeings

def search_seeings(user_ids):
    placeholders = sql_placeholder(user_ids)
    sql = f"SELECT event_id FROM Seeings WHERE user_id IN ({placeholders})"
    return db.query(sql, user_ids)

def add_event(*args):
    # This one is in db.py
    return db.add_event(*args)

def get_events():
    sql = "SELECT id, movie, location, showtime FROM Events"
    return db.query(sql)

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


def search(movie=None, location=None, showtime_from=None, showtime_to=None, user=None, message=None, tags=None, user_id=None):
    result_events = []

    user_ids = []

    event_ids_from_messages_and_tags_and_users = []

    if user:
        user_ids += search_user_by_name_fragment(user) #TODO event_ids from user_ids vis a vis Seeings

    if user_id:
        user_ids.append(user_id)

    if user_ids:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in search_seeings(user_ids)]

    if message:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in search_messages(message)]

    if tags:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in search_taggings(tags)]
    
    if movie or location or showtime_from or event_ids_from_messages_and_tags_and_users:
        result_events += search_events(movie, location, showtime_from, showtime_to, event_ids_from_messages_and_tags_and_users) # event_id, movie, location, showtime

    if not result_events:
        result_events = get_events() # TODO: implement paging
    
    result_event_ids = [i[0] for i in result_events]

    latest_messages = get_latest_messages_for(result_event_ids) # event_id, message, user_id
    event_tag_tagname = get_tags_for(result_event_ids) # event_id, tag_id, tag
    seeings = get_seeings_for(result_event_ids)


    return result_events, latest_messages, event_tag_tagname, seeings
def get_events_seen_by(user_id):
    sql = """
        SELECT e.id, e.movie, e.location, e.showtime
        FROM Events e
        JOIN Seeings s ON s.event_id = e.id
        WHERE s.user_id = ?
        ORDER BY e.showtime DESC
    """
    return db.query(sql, [user_id])

def get_messages_by_user(user_id):
    sql = """
        SELECT m.id, m.event_id, m.user_id, u.username, m.created_on, m.message, e.movie
        FROM Messages m
        LEFT JOIN Users u ON u.id = m.user_id
        LEFT JOIN Events e ON e.id = m.event_id
        WHERE m.user_id = ?
        ORDER BY m.created_on DESC, m.id DESC
    """
    return db.query(sql, [user_id])

def get_event(event_id):
    sql = "SELECT id, movie, location, showtime FROM Events WHERE id = ?"
    return db.query(sql, [event_id])

def get_event_tags_with_counts(event_id, user_id):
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

def get_messages_for_event(event_id):
    sql = """
        SELECT m.id, m.event_id, m.user_id, u.username, m.created_on, m.message
        FROM Messages m
        LEFT JOIN Users u ON u.id = m.user_id
        WHERE m.event_id = ?
        ORDER BY m.created_on DESC, m.id DESC
    """
    return db.query(sql, [event_id])

def add_message(event_id, user_id, message):
    created_on = dt.datetime.now().strftime("%Y-%m-%dT%H%M")
    sql = "INSERT INTO Messages (event_id, user_id, created_on, message) VALUES (?, ?, ?, ?)"
    return db.execute(sql, [event_id, user_id, created_on, message])

def add_tagging(tag_id, event_id, user_id):
    existing = db.query(
        "SELECT id FROM Taggings WHERE tag_id = ? AND event_id = ? AND user_id = ?",
        [tag_id, event_id, user_id])
    if existing:
        return  # already tagged by this user
    sql = "INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)"
    return db.execute(sql, [tag_id, event_id, user_id])

def remove_tagging(tag_id, event_id, user_id):
    sql = "DELETE FROM Taggings WHERE tag_id = ? AND event_id = ? AND user_id = ?"
    return db.execute(sql, [tag_id, event_id, user_id])

def add_seeing(event_id, user_id):
    existing = db.query(
        "SELECT id FROM Seeings WHERE event_id = ? AND user_id = ?",
        [event_id, user_id])
    if existing:
        return  # already marked as seen
    sql = "INSERT INTO Seeings (event_id, user_id) VALUES (?, ?)"
    return db.execute(sql, [event_id, user_id])

def remove_seeing(event_id, user_id):
    sql = "DELETE FROM Seeings WHERE event_id = ? AND user_id = ?"
    return db.execute(sql, [event_id, user_id])
