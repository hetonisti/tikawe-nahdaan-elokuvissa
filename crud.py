# Cross-table search orchestration. Table-specific queries live in
# users.py, events.py, seeings.py, tags.py and messages.py.
#
# seeings and tags are imported with aliases because the search()
# signature has parameters/locals with the same names.

import datetime as dt

import db
import events
import messages
import users
import seeings as seeings_table
import tags as tags_table


def add_event(movie, location, showtime, users, new_tag, tags=None):
    """Create an event and its Seeings, Taggings and Can_modify_event rows
    in one transaction. Form-derived ids arrive as strings."""
    users = [int(u) for u in users]
    tags = [int(t) for t in tags] if tags else []
    created_on = dt.datetime.now().strftime("%Y-%m-%dT%H%M")

    with db.transaction() as con:
        result = con.execute(
            "INSERT INTO Events (movie, location, showtime, created_on) VALUES (?, ?, ?, ?)",
            [movie, location, showtime, created_on])
        event_id = result.lastrowid

        if new_tag:
            new_tag_id = con.execute("INSERT INTO Tags (tag) VALUES (?)", [new_tag]).lastrowid
            tags.append(new_tag_id)

        for user_id in users:
            con.execute("INSERT INTO Seeings (event_id, user_id) VALUES (?, ?)",
                        [event_id, user_id])
        for tag_id in tags:
            con.execute("INSERT INTO Taggings (tag_id, event_id, user_id) VALUES (?, ?, ?)",
                        [tag_id, event_id, users[0]])
        con.execute("INSERT INTO Can_modify_event (event_id, user_id) VALUES (?, ?)",
                    [event_id, users[0]])

    return event_id

def search(movie=None, location=None, showtime_from=None, showtime_to=None, user=None, message=None, tags=None, user_id=None):
    result_events = []

    user_ids = []

    event_ids_from_messages_and_tags_and_users = []

    if user:
        user_ids += [r[0] for r in users.search_user_by_name_fragment(user)] #TODO event_ids from user_ids vis a vis Seeings

    if user_id:
        user_ids.append(user_id)

    if user_ids:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in seeings_table.search_seeings(user_ids)]

    if message:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in messages.search_messages(message)]

    if tags:
        event_ids_from_messages_and_tags_and_users += [r[0] for r in tags_table.search_taggings(tags)]

    if movie or location or showtime_from or event_ids_from_messages_and_tags_and_users:
        result_events += events.search_events(movie, location, showtime_from, showtime_to, event_ids_from_messages_and_tags_and_users) # event_id, movie, location, showtime

    if not result_events:
        result_events = events.get_events() # TODO: implement paging

    result_event_ids = [i[0] for i in result_events]

    latest_messages = messages.get_latest_messages_for(result_event_ids) # event_id, message, user_id
    event_tag_tagname = tags_table.get_tags_for(result_event_ids) # event_id, tag_id, tag
    seeings = seeings_table.get_seeings_for(result_event_ids)

    return result_events, latest_messages, event_tag_tagname, seeings
