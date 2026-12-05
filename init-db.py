"""Initialize a new database with schema and seed data similar to the current one.

Usage:
    venv/bin/python init-db.py [database_file]
    or in (venv): python3 init-db.py [database_file]

Creates the given database file (default: database.db), runs schema.sql,
and fills it with users, events, viewings, tags, taggings and messages.

The user passwords are freshly hashed, so they differ from the original
database: every seeded user's password is "salasana".
"""
import datetime as dt
import os
import sqlite3
import sys

from werkzeug.security import generate_password_hash

SCHEMA_FILE = "schema.sql"

# id, username, password (hashed on insert)
USERS = [
    (1, "herra", "salasana"),
    (2, "kana", "salasana"),
    (3, "tipu", "salasana"),
    (4, "loordi", "salasana"),
    (5, "kreivi", "salasana"),
    (6, "kreivi2", "salasana"),
]

# id, movie, location, showtime
EVENTS = [
    (1, "Dyyni", "Tennistapatsi ISENSE", "2012-12-12T20:15"),
    (2, "Rounders - Ässä hihassa", "Tennispalatsi 15", "2023-12-12T12:00"),
    (3, "Laskettelukeskus", "Tennistapatsi ISENSE", "2024-02-20T22:02"),
    (4, "Persikanpoimijoiden kylä", "Gilda 2", "2026-11-23T13:15"),
    (5, "Dead Air - Ilman käsiä", "Kinopalatsi 4", "2025-12-10T12:00"),
    (6, "Kalman kyydissä", "Gilda 1", "2021-11-20T23:00"),
    (7, "Rakkautta ilman rajoja", "IMAX", "2025-02-14T19:00"),
    (8, "Kong - Kuninkaan paluu", "Tennispalatsi ISENSE", "2026-12-13T20:00"),
    (9, "Remonttireiskan tyyliin", "Kinopalatsi 4", "1999-10-10T20:00"),
    (10, "Kovat korstot 2", "Tennispalatsi 13", "2017-02-15T13:15"),
    (11, "Raisua kyytiä 3", "Tennispalatsi ISENSE", "2026-03-20T13:00"),
    (12, "Dyyni 2", "Tennispalatsi ISENSE", "2026-11-28T21:00"),
    (13, "You can see everything", "Tennispalatsi ISENSE", "2026-11-25T21:15"),
]

# event_id, user_id — every user added to the event at creation gets modify rights
CAN_MODIFY_EVENT = [
    (1, 1), (1, 2), (1, 3),
    (2, 1), (2, 2),
    (3, 1),
    (4, 1), (4, 2), (4, 3), (4, 4),
    (5, 1), (5, 3),
    (6, 1), (6, 2),
    (7, 1), (7, 2),
    (8, 1), (8, 2),
    (9, 1), (9, 3),
    (10, 1),
    (11, 1), (11, 2),
    (12, 1), (12, 2), (12, 3),
    (13, 2), (13, 4),
]

# event_id, user_id
VIEWINGS = [
    (1, 1), (1, 2), (1, 3),
    (2, 1), (2, 2),
    (3, 1),
    (4, 1), (4, 2), (4, 3), (4, 4),
    (5, 1), (5, 3),
    (6, 1), (6, 2),
    (7, 1), (7, 2),
    (8, 1), (8, 2),
    (9, 1), (9, 3),
    (10, 1),
    (11, 1), (11, 2),
    (12, 1), (12, 2), (12, 3),
    (13, 2), (13, 4),
]

# id, tag
TAGS = [
    (1, "Draama"), (2, "Komedia"), (3, "Trilleri"), (4, "Kauhu"),
    (5, "Romantiikka"), (6, "Toiminta"), (7, "Autoilu"),
    (8, "Ensi-ilta"), (9, "Dokumentti"),
]

# tag_id, event_id, user_id
TAGGINGS = [
    (1, 2, 1), (2, 2, 1),
    (1, 4, 1), (5, 4, 4),
    (3, 5, 3), (2, 5, 1), (3, 5, 1),
    (4, 6, 1),
    (5, 7, 1),
    (6, 8, 1),
    (1, 9, 1), (5, 9, 1),
    (3, 10, 1), (5, 10, 1), (6, 10, 1),
    (6, 11, 1), (7, 11, 1),
    (7, 1, 1),
    (8, 12, 1),
    (8, 13, 4), (9, 13, 4), (4, 13, 4),
]

# event_id, user_id, created_on, message
MESSAGES = [
    (1, 1, "2026-11-27T18:30", "Perusleffa"),
    (2, 2, "2026-11-27T18:30", "Ihan huippua. Koko matkan penkin reunalla!"),
    (3, 3, "2026-11-27T18:30", "Ei elokuva!"),
    (1, 1, "2026-11-28T21:04", "lol hei! :D"),
]

# created_on is "now" so the expiry trigger (5 min after created_on)
# does not wipe Can_modify_event for the freshly seeded events.
CREATED_ON = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def main():
    database_file = sys.argv[1] if len(sys.argv) > 1 else "database.db"
    if os.path.exists(database_file):
        sys.exit(f"ERROR: {database_file} already exists.")

    with open(SCHEMA_FILE) as f:
        schema = f.read()

    con = sqlite3.connect(database_file)
    con.executescript(schema)

    con.executemany(
        "INSERT INTO Users (id, username, password_hash) VALUES (?, ?, ?)",
        [(id, name, generate_password_hash(pw)) for id, name, pw in USERS],
    )
    con.executemany(
        "INSERT INTO Events (id, movie, location, showtime, created_on) VALUES (?, ?, ?, ?, ?)",
        [(id, movie, location, showtime, CREATED_ON) for id, movie, location, showtime in EVENTS],
    )
    con.executemany(
        "INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
        CAN_MODIFY_EVENT,
    )
    con.executemany(
        "INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)",
        VIEWINGS,
    )
    con.executemany(
        "INSERT INTO Tags (id, tag) VALUES (?, ?)",
        TAGS,
    )
    con.executemany(
        "INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
        TAGGINGS,
    )
    con.executemany(
        "INSERT INTO Messages (event_id, user_id, created_on, message) VALUES (?, ?, ?, ?)",
        MESSAGES,
    )

    con.commit()
    con.close()
    print(f"Created {database_file} from schema.sql with example data.")


if __name__ == "__main__":
    main()
