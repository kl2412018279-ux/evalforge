import re, json

def contains(output: str, expected: str) -> bool:
    return expected.lower() in output.lower()

def not_contains(output: str, expected: str) -> bool:
    return expected.lower() not in output.lower()

def regex(output: str, expected: str) -> bool:
    return re.search(expected, output, re.IGNORECASE) is not None

def is_json(output: str, expected=None) -> bool:
    text = output.strip().removeprefix("```json").removesuffix("```").strip()
    try:
        json.loads(text)
        return True
    except json.JSONDecodeError:
        return False

SCORERS = {"contains": contains, "not_contains": not_contains, "regex": regex, "is_json": is_json}