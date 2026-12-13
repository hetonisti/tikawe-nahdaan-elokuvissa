"""Validation and small SQL helpers shared by routes and queries."""
import datetime as dt

# Length limits for user input (in characters)
MAX_USERNAME_LENGTH = 50
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 64
MAX_MESSAGE_LENGTH = 500
MAX_TAG_LENGTH = 50
MAX_NAME_LENGTH = 200  # movie titles and locations
USERNAME_EXTRA_CHARS = "_.-"  # allowed in usernames besides letters and digits
USERNAME_CHARS_TEXT = "kirjaimet, numerot, ja merkit " + " ".join(USERNAME_EXTRA_CHARS)


def sql_placeholder(ids: list) -> str:
    """Create placeholders to pass SQL arguments into"""
    return ", ".join("?" for _ in ids)


def validate_string(user_input: str, max_length: int, min_length: int = 1) -> dict:
    """Validate user input"""
    output = {"valid": True, "errors": "", "user_input": user_input}
    errors = []
    if not user_input.strip():
        output["valid"] = False
        errors.append("ei voi olla tyhjä")
    elif len(user_input) < min_length:
        output["valid"] = False
        errors.append(f"liian lyhyt (alle {min_length} merkkiä)")
    if len(user_input) > max_length:
        output["valid"] = False
        errors.append(f"liian pitkä (yli {max_length} merkkiä)")
    output["errors"] = ", ".join(errors)
    return output


def validate_datetime(user_input: str) -> dict:
    """Validate user input datetime"""
    output = {"valid": True, "errors": "", "user_input": user_input}
    try:
        dt.datetime.fromisoformat(user_input)
    except ValueError:
        output["valid"] = False
        output["errors"] = "päivämäärä ja aika ei ole vaaditussa muodossa muodossa"
    return output


def validate_username(username: str) -> dict:
    """Validate a username: length plus allowed characters."""
    result = validate_string(username, MAX_USERNAME_LENGTH)
    if result["valid"] and not all(
            ch.isalnum() or ch in USERNAME_EXTRA_CHARS for ch in username):
        result["valid"] = False
        result["errors"] = f"kelpaavat vain {USERNAME_CHARS_TEXT}"
    return result


def validate_event_fields(movie: str, location: str, showtime: str,
                          new_tag: str | None = None) -> list:
    """Validate the event form's shared fields.

    Returns a list of Finnish error messages, empty when all is well.
    Shared by event creation and editing; duplicate and participant
    checks stay with the routes.
    """
    errors = []
    for value, required, label, max_length in (
            (movie, "nimi vaaditaan", "nimi", MAX_NAME_LENGTH),
            (location, "sijainti vaaditaan", "sijainti", MAX_NAME_LENGTH)):
        if not value:
            errors.append(required)
        else:
            validation = validate_string(value, max_length)
            if not validation["valid"]:
                errors.append(
                    f"{label} ei täyttänyt vaatimuksia: {validation['errors']}")

    if not showtime:
        errors.append("näytösaika vaaditaan")
    elif not validate_datetime(showtime)["valid"]:
        errors.append("näytösaika on virheellinen")

    if new_tag:
        validation = validate_string(new_tag, MAX_TAG_LENGTH)
        if not validation["valid"]:
            errors.append(f"uusi tagi ei kelpaa: {validation['errors']}")
    return errors


def format_datetime(value: str) -> str:
    """Format an ISO datetime string as '30.5.2025 klo 9:25'.

    Returns an empty string for empty input and the original string
    unchanged if it cannot be parsed as a datetime.
    """
    if not value:
        return ""
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError:
        return value
    return (f"{parsed.day}.{parsed.month}.{parsed.year} "
            f"klo {parsed.hour}:{parsed.minute:02d}")
