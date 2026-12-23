import json
import re

JUDGE_PROMPT = """You are a strict evaluator of AI assistant responses.

USER PROMPT:
{prompt}

AI RESPONSE:
{output}

CRITERIA:
{criteria}

Rate how well the AI RESPONSE meets the CRITERIA on a scale of 1 to 5:
1 = completely fails, 3 = partially meets, 5 = fully meets.

Respond with ONLY a JSON object, no other text:
{{"score": <integer 1-5>, "reason": "<one short sentence>"}}"""


def judge(provider, prompt, output, criteria):
    """Ask an LLM to grade a response. Returns (score, reason)."""
    raw = provider.complete(JUDGE_PROMPT.format(prompt=prompt, output=output, criteria=criteria))["output"]

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return 0, f"judge gave no JSON: {raw[:60]}"

    try:
        data = json.loads(match.group())
        score = int(data.get("score", 0))
    except (json.JSONDecodeError, ValueError, TypeError):
        return 0, f"judge output unreadable: {raw[:60]}"

    return score, str(data.get("reason", ""))