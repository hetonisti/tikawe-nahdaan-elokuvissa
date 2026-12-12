"""Validation and small SQL helpers shared by routes and queries."""
import datetime as dt


def sql_placeholder(ids) -> str:
    """Create placeholders to pass SQL arguments into"""
    return ", ".join("?" for _ in ids)


def validate_string(user_input: str, max_length: int, min_length=1) -> dict:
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
