"""Validation and small SQL helpers shared by routes and queries."""
import datetime as dt

def sql_placeholder(list):
    return ", ".join("?" for _ in list)

def validate_string(input: str, max_length: int, min_length=1) -> dict:
    output = {"valid" : True, "errors" : "", "input" : input}
    errors = []
    if not input.strip():
        output["valid"] = False
        errors.append("ei voi olla tyhjä")
    elif len(input) < min_length:
        output["valid"] = False
        errors.append(f"liian lyhyt (alle {min_length} merkkiä)")
    if len(input) > max_length:
        output["valid"] = False
        errors.append(f"liian pitkä (yli {max_length} merkkiä)")
    output["errors"] = ", ".join(errors)
    return output

def validate_datetime(input: str) -> dict:
    output = {"valid" : True, "errors" : "", "input" : input}
    try:
        dt.datetime.fromisoformat(input)
    except ValueError:
        output["valid"] = False
        output["errors"] = f"päivämäärä ja aika ei ole vaaditussa muodossa muodossa"
    return output