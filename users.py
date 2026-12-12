"""CRUD and lookup functions for the Users table."""
from flask import session
import db
from utils import sql_placeholder


def create_user(username, password_hash):
    """Insert a new user and return the result."""
    sql = "INSERT INTO Users (username, password_hash) VALUES (?,?)"
    return db.execute(sql, [username, password_hash])


def search_user_and_password(username):
    """Return id and password hash for a username, or None."""
    sql = "SELECT id, password_hash FROM Users WHERE username = ?"
    rows = db.query(sql, [username])
    return rows[0] if rows else None


def search_user_by_name_fragment(username_fragment):
    """Return ids of users whose username contains the fragment."""
    sql = "SELECT id FROM Users WHERE username LIKE ?"
    return db.query(sql, [f"%{username_fragment}%"])


def get_usernames_for(user_ids):
    """Return id and username for the given user ids."""
    placeholders = sql_placeholder(user_ids)
    sql = f"SELECT DISTINCT id, username FROM Users WHERE id IN ({placeholders})"
    return db.query(sql, user_ids)


def get_other_users():
    """Return all users except the session user, alphabetically."""
    sql_users = "SELECT id, username FROM Users ORDER BY username COLLATE NOCASE"
    users = db.query(sql_users)
    if session["user_id"]:
        my_id_at = [u["id"] for u in users].index(session["user_id"])
        users.pop(my_id_at)
    return users


def get_all_users():
    """Return all users, alphabetically."""
    sql = "SELECT id, username FROM Users ORDER BY username COLLATE NOCASE"
    return db.query(sql)
