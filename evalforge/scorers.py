import json
import re
import jsonschema
from evalforge.judge import judge

# Every scorer: (output, check, ctx) -> (passed: bool, note: str)


def _extract_json(output):
    text = output.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def contains(output, check, ctx):
    value = check["value"]
    ok = value.lower() in output.lower()
    return ok, "" if ok else f"missing '{value}'"


def not_contains(output, check, ctx):
    value = check["value"]
    ok = value.lower() not in output.lower()
    return ok, "" if ok else f"should not contain '{value}'"


def regex(output, check, ctx):
    pattern = check["value"]
    ok = re.search(pattern, output, re.IGNORECASE) is not None
    return ok, "" if ok else f"no match for /{pattern}/"


def is_json(output, check, ctx):
    try:
        _extract_json(output)
        return True, ""
    except json.JSONDecodeError:
        return False, "not valid JSON"


def json_schema(output, check, ctx):
    try:
        data = _extract_json(output)
    except json.JSONDecodeError:
        return False, "not valid JSON"
    try:
        jsonschema.validate(data, check["schema"])
        return True, ""
    except jsonschema.ValidationError as e:
        return False, f"schema: {e.message}"


def llm_judge(output, check, ctx):
    min_score = check.get("min_score", 4)
    score, reason = judge(ctx["judge"], ctx["prompt"], output, check["criteria"])
    return score >= min_score, f"judge {score}/5: {reason}"


SCORERS = {
    "contains": contains,
    "not_contains": not_contains,
    "regex": regex,
    "is_json": is_json,
    "json_schema": json_schema,
    "llm_judge": llm_judge,
}