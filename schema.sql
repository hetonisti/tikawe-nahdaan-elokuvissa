CREATE TABLE Users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE Events (
    id INTEGER PRIMARY KEY,
    movie TEXT NOT NULL,
    location TEXT NOT NULL,
    showtime DATETIME NOT NULL,
    created_on DATETIME NOT NULL,
    can_modify INTEGER NOT NULL DEFAULT 1,

    UNIQUE (movie, location, showtime)
);

-- Events older than 5 minutes lose their modify rights.
-- SQLite has no timed triggers, so this runs on Events writes.
CREATE TRIGGER Events_expire_after_insert AFTER INSERT ON Events
BEGIN
    UPDATE Events
    SET can_modify = 0
    WHERE can_modify = 1
      AND created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes');
    DELETE FROM Can_modify_event
    WHERE event_id IN (
        SELECT id FROM Events
        WHERE created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes')
    );
END;

CREATE TRIGGER Events_expire_after_update AFTER UPDATE ON Events
BEGIN
    UPDATE Events
    SET can_modify = 0
    WHERE can_modify = 1
      AND created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes');
    DELETE FROM Can_modify_event
    WHERE event_id IN (
        SELECT id FROM Events
        WHERE created_on <= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-5 minutes')
    );
END;

CREATE TABLE Can_modify_event (
    id INTEGER PRIMARY KEY,
    event_id INTEGER REFERENCES Events NOT NULL,
    user_id INTEGER REFERENCES Users NOT NULL
);

CREATE TABLE Viewings (
    id INTEGER PRIMARY KEY,
    event_id INTEGER REFERENCES Events NOT NULL,
    user_id INTEGER REFERENCES Users NOT NULL,

    UNIQUE (event_id, user_id)
);

Create TABLE Tags (
    id INTEGER PRIMARY KEY,
    tag TEXT NOT NULL
);

CREATE TABLE Taggings (
    id INTEGER PRIMARY KEY,
    tag_id INTEGER REFERENCES Tags NOT NULL,
    event_id INTEGER REFERENCES Events NOT NULL,
    user_id INTEGER REFERENCES Users NOT NULL
);

CREATE TABLE Messages (
    id INTEGER PRIMARY KEY,
    event_id INTEGER REFERENCES Events NOT NULL,
    user_id INTEGER REFERENCES Users NOT NULL,
    created_on DATETIME NOT NULL,
    message TEXT NOT NULL
);