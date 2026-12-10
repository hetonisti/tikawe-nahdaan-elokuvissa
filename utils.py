from string import whitespace
import datetime as dt

def sql_placeholder(list):
    return ", ".join("?" for _ in list)

def validate_string(input: str, max_length: int) -> dict:
    output = {"valid" : True, "errors" : "", "input" : input}
    errors = []
    if len(input.strip()) == 0:
        output["valid"] = False
        errors.append("ei voi olla tyhjä")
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