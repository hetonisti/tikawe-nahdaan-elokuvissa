import db
from utils import sql_placeholder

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
