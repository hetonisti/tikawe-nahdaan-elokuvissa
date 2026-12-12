"""Initialize a new database with a large amount of test data.

Usage:
    venv/bin/python init-db.py [database_file]
    or in (venv): python3 init-db.py [database_file]

Creates the given database file (default: database.db), runs schema.sql,
and fills it with bulk data for testing purposes:

    - 300 users, all with the password "123"
    - 3000 events built from 15 recycled movie names with running numbers
    - 50 tags, with 1-3 taggings per event
    - 2-5 viewers per event (who also get modify rights)
    - messages on every fifth event

The data is generated deterministically (fixed random seed), so re-running
the script produces the same database every time.
"""
import datetime as dt
import os
import random
import sqlite3
import sys

from werkzeug.security import generate_password_hash

SCHEMA_FILE = "schema.sql"

NUM_USERS = 300
MOVIE_NAMES = [
    "Dyyni", "Rounders - Ässä hihassa", "Laskettelukeskus",
    "Persikanpoimijoiden kylä", "Dead Air - Ilman käsiä", "Kalman kyydissä",
    "Rakkautta ilman rajoja", "Kong - Kuninkaan paluu", "Remonttireiskan tyyliin",
    "Kovat korstot", "Raisua kyytiä", "You can see everything",
    "Hiljaisuuden joka kattaa", "Viimeinen dina", "Aamun ratsumiehet",
]
LOCATIONS = [
    "Tennispalatsi ISENSE", "Tennispalatsi 15", "Kinopalatsi 4",
    "Gilda 1", "Gilda 2", "IMAX", "Tennispalatsi 13", "Flamingo Kino 1",
]
TAG_NAMES = [
    "Draama", "Komedia", "Trilleri", "Kauhu", "Romantiikka", "Toiminta",
    "Autoilu", "Ensi-ilta", "Dokumentti", "Animaatio", "Sci-fi", "Fantasia",
    "Musiikki", "Historia", "Sota", "Länkkäri", "Jännitys", "Perhe",
    "Nuoret", "Ruotsalainen", "Ranskalainen", "Amerikkalainen", "Suomalainen",
    "Japanilainen", "Mustavalkoinen", "Kahden hengen ilta", "Ryhmäillta",
    "Uusinta", "Klassikko", "Alkuperäinen", "Jatko-osa", "Novelli",
    "Palkittu", "Ohutlevy", "Maraton", "Pikaruoka", "Halpa tiistai",
    "Yöprojektio", "Päiväruoka", "Keskiviikkokinot", "Impivaara", "Alkoholiton",
    "Täydet rivit", "Tyhjä sali", "Konesali", "Korkosauna", "Rivin reunimmainen",
    "Parveke", "Nojatuoli",
]
# Guarantee exactly 50 unique tags even if the list above drifts.
TAG_NAMES = (TAG_NAMES + [f"Laji {i}" for i in range(1, 100)])[:50]

PASSWORD = "123"
EVENTS_PER_NAME = 200  # 15 names x 200 = 3000 events
SEED = 42

# Events are created "now" so the expiry trigger (5 min after created_on)
# does not wipe Can_modify_event for the freshly seeded events.
CREATED_ON = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

random.seed(SEED)


def showtime(i):
    """Spread showtimes deterministically between 2015 and 2027."""
    day = dt.date(2015, 1, 1) + dt.timedelta(days=(i * 17) % (365 * 12))
    hour = 10 + (i * 3) % 11
    minute = (i * 15) % 60
    return f"{day.isoformat()}T{hour:02d}:{minute:02d}"


def main():
    """Create the database file, apply schema.sql, and fill it with test data."""
    database_file = sys.argv[1] if len(sys.argv) > 1 else "database.db"
    if os.path.exists(database_file):
        sys.exit(f"ERROR: {database_file} already exists.")

    with open(SCHEMA_FILE, encoding="utf-8") as f:
        schema = f.read()

    con = sqlite3.connect(database_file)
    con.executescript(schema)

    # Users: testaaja1 ... testaaja300, all with password "123".
    users = [
        (i, f"testaaja{i}", generate_password_hash(PASSWORD))
        for i in range(1, NUM_USERS + 1)
    ]
    con.executemany(
        "INSERT INTO Users (id, username, password_hash) VALUES (?, ?, ?)",
        users,
    )

    # Events: 15 recycled names, each with running numbers.
    events = []
    for i in range(1, EVENTS_PER_NAME * len(MOVIE_NAMES) + 1):
        name = MOVIE_NAMES[(i - 1) % len(MOVIE_NAMES)]
        events.append(
            (i, f"{name} {i}", LOCATIONS[i % len(LOCATIONS)],
             showtime(i), CREATED_ON)
        )
    con.executemany(
        "INSERT INTO Events (id, movie, location, showtime, created_on) "
        "VALUES (?, ?, ?, ?, ?)",
        events,
    )

    # Viewings and modify rights: 2-5 users per event, creator first.
    viewings = []
    can_modify = []
    taggings = []
    num_tags = len(TAG_NAMES)
    for event_id in range(1, len(events) + 1):
        count = random.randint(2, 5)
        viewers = random.sample(range(1, NUM_USERS + 1), count)
        for user_id in viewers:
            viewings.append((event_id, user_id))
            can_modify.append((event_id, user_id))
        # 1-3 tags per event, tagged by the first viewer.
        creator = viewers[0]
        for tag_id in random.sample(range(1, num_tags + 1), random.randint(1, 3)):
            taggings.append((tag_id, event_id, creator))

    con.executemany(
        "INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)",
        viewings,
    )
    con.executemany(
        "INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
        can_modify,
    )
    con.executemany(
        "INSERT INTO Tags (id, tag) VALUES (?, ?)",
        [(i, tag) for i, tag in enumerate(TAG_NAMES, start=1)],
    )
    con.executemany(
        "INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
        taggings,
    )

    # A message on every fifth event, from its first viewer.
    messages = []
    for event_id in range(5, len(events) + 1, 5):
        user_id = viewings[event_id - 1][1]
        messages.append(
            (event_id, user_id, "2026-12-01T18:00",
             f"Testiviesti tapahtumalle {event_id}.")
        )
    con.executemany(
        "INSERT INTO Messages (event_id, user_id, created_on, message) "
        "VALUES (?, ?, ?, ?)",
        messages,
    )

    con.commit()
    con.close()
    print(
        f"Created {database_file} from schema.sql: "
        f"{len(users)} users, {len(events)} events, "
        f"{num_tags} tags, {len(taggings)} taggings, "
        f"{len(viewings)} viewings, {len(messages)} messages."
    )
    print(f'Every user\'s password is "{PASSWORD}".')


if __name__ == "__main__":
    main()
