"""Seed a very large test database for paging and performance testing.

Usage:
    venv/bin/python seed.py [database_file]
    or in (venv): python3 seed.py [database_file]

Creates the given database file (default: database.db) and fills it with:

    - 1000 users, all with the password "123"
    - 100000 events built from 15 recycled movie names with running numbers
    - 2-5 viewings and matching modify rights per event
    - 10 taggings per event (1000000 in total)
    - 10 messages per event (1000000 in total)

Speed comes from three tricks that seed.py does not need at its scale:

    - the expiry triggers are dropped during the load and recreated after it,
      because each per-row trigger run would otherwise scan the Events table;
    - PRAGMAs turn off journaling and syncing for the one big transaction;
    - rows are fed to executemany as generators, never as full lists.

The data is generated deterministically (fixed random seed), so re-running
the script produces the same database every time.
"""
import datetime as dt
import os
import random
import sqlite3
import sys
import time

from werkzeug.security import generate_password_hash

SCHEMA_FILE = "schema.sql"

NUM_USERS = 1000
NUM_EVENTS = 100_000
MESSAGES_PER_EVENT = 10
TAGGINGS_PER_EVENT = 10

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
SEED = 42

# Events are created "now" so the expiry trigger (5 min after created_on)
# does not wipe Can_modify_event for the freshly seeded events.
CREATED_ON = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

# The expiry triggers from schema.sql, recreated after the bulk load.
# Keep in sync with schema.sql.
EXPIRE_TRIGGERS = (
    """
    CREATE TRIGGER Events_expire_after_insert AFTER INSERT ON Events
    BEGIN
        UPDATE Events
        SET can_be_modified = 0
        WHERE can_be_modified = 1
          AND created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes');
        DELETE FROM Can_modify_event
        WHERE event_id IN (
            SELECT id FROM Events
            WHERE created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes')
        );
    END;
    """,
    """
    CREATE TRIGGER Events_expire_after_update AFTER UPDATE ON Events
    BEGIN
        UPDATE Events
        SET can_be_modified = 0
        WHERE can_be_modified = 1
          AND created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes');
        DELETE FROM Can_modify_event
        WHERE event_id IN (
            SELECT id FROM Events
            WHERE created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes')
        );
    END;
    """,
)

random.seed(SEED)


def showtime(i):
    """Spread showtimes deterministically between 2015 and 2027."""
    day = dt.date(2015, 1, 1) + dt.timedelta(days=(i * 17) % (365 * 12))
    hour = 10 + (i * 3) % 11
    minute = (i * 15) % 60
    return f"{day.isoformat()}T{hour:02d}:{minute:02d}"


def viewers_per_event():
    """Sample 2-5 distinct viewers for each event, creator first."""
    return [
        random.sample(range(1, NUM_USERS + 1), random.randint(2, 5))
        for _ in range(1, NUM_EVENTS + 1)
    ]


def gen_events():
    """Yield event rows: 15 recycled names, each with running numbers."""
    for i in range(1, NUM_EVENTS + 1):
        name = MOVIE_NAMES[(i - 1) % len(MOVIE_NAMES)]
        yield (i, f"{name} {i}", LOCATIONS[i % len(LOCATIONS)],
               showtime(i), CREATED_ON)


def gen_viewings(viewers_by_event):
    """Yield one viewing row per attendee."""
    for event_id, viewers in enumerate(viewers_by_event, start=1):
        for user_id in viewers:
            yield (event_id, user_id)


def gen_taggings(viewers_by_event):
    """Yield TAGGINGS_PER_EVENT rows per event, from distinct tags."""
    for event_id, viewers in enumerate(viewers_by_event, start=1):
        creator = viewers[0]
        for tag_id in random.sample(range(1, len(TAG_NAMES) + 1),
                                    TAGGINGS_PER_EVENT):
            yield (tag_id, event_id, creator)


def gen_messages(viewers_by_event):
    """Yield MESSAGES_PER_EVENT rows per event, from its viewers."""
    for event_id, viewers in enumerate(viewers_by_event, start=1):
        for j in range(MESSAGES_PER_EVENT):
            user_id = viewers[j % len(viewers)]
            day = 1 + (event_id + j) % 28
            created = f"2026-12-{day:02d}T18:00"
            yield (event_id, user_id, created,
                   f"Viesti {j + 1} näytökseen {event_id}. Hyvä elokuva!")


def timed_load(con, label, sql, rows):
    """Run one executemany insert and print how long it took."""
    start = time.perf_counter()
    con.executemany(sql, rows)
    print(f"  {label}: {time.perf_counter() - start:.1f} s")


def main():
    """Create the database file, apply schema.sql, and bulk-load test data."""
    database_file = sys.argv[1] if len(sys.argv) > 1 else "database.db"
    if os.path.exists(database_file):
        sys.exit(f"ERROR: {database_file} already exists.")

    with open(SCHEMA_FILE, encoding="utf-8") as f:
        schema = f.read()

    start = time.perf_counter()
    con = sqlite3.connect(database_file)
    con.executescript(schema)

    # A per-row expiry trigger would scan Events on every insert: O(n^2)
    # at this scale. Drop the triggers, load, then recreate them.
    con.execute("DROP TRIGGER IF EXISTS Events_expire_after_insert")
    con.execute("DROP TRIGGER IF EXISTS Events_expire_after_update")
    con.execute("PRAGMA journal_mode = OFF")
    con.execute("PRAGMA synchronous = OFF")
    con.execute("PRAGMA cache_size = -64000")

    # One shared hash: 1000 scrypt runs would dominate the whole runtime.
    password_hash = generate_password_hash(PASSWORD)
    con.executemany(
        "INSERT INTO Users (id, username, password_hash) VALUES (?, ?, ?)",
        ((i, f"testaaja{i}", password_hash)
         for i in range(1, NUM_USERS + 1)),
    )

    viewers_by_event = viewers_per_event()

    timed_load(con, "events",
               "INSERT INTO Events (id, movie, location, showtime, created_on, can_be_modified) "
               "VALUES (?, ?, ?, ?, ?, 0)", gen_events())
    timed_load(con, "viewings",
               "INSERT INTO Viewings (event_id, user_id) VALUES (?, ?)",
               gen_viewings(viewers_by_event))
    timed_load(con, "modify rights",
               "INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
               gen_viewings(viewers_by_event))
    timed_load(con, "tags",
               "INSERT INTO Tags (id, tag) VALUES (?, ?)",
               enumerate(TAG_NAMES, start=1))
    timed_load(con, "taggings",
               "INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
               gen_taggings(viewers_by_event))
    timed_load(con, "messages",
               "INSERT INTO Messages (event_id, user_id, created_on, message) "
               "VALUES (?, ?, ?, ?)", gen_messages(viewers_by_event))

    for trigger_sql in EXPIRE_TRIGGERS:
        con.execute(trigger_sql)
    con.commit()
    con.close()
    elapsed = time.perf_counter() - start

    num_viewings = sum(len(v) for v in viewers_by_event)
    print(
        f"Created {database_file} from schema.sql in {elapsed:.1f} s: "
        f"{NUM_USERS} users, {NUM_EVENTS} events, {len(TAG_NAMES)} tags, "
        f"{NUM_EVENTS * TAGGINGS_PER_EVENT} taggings, "
        f"{num_viewings} viewings, "
        f"{NUM_EVENTS * MESSAGES_PER_EVENT} messages."
    )
    print(f'Every user\'s password is "{PASSWORD}".')


if __name__ == "__main__":
    main()
