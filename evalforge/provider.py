import os
import time
from openai import OpenAI

LOCAL_URL = "http://localhost:11434/v1"

# When each address was last called. The model and the judge share one free quota,
# so they share one clock.
LAST_CALL = {}


def is_local(base_url):
    return "localhost" in base_url or "127.0.0.1" in base_url


class Provider:
    """Any OpenAI-compatible endpoint: Ollama (default), OpenAI, Azure, Gemini, etc.

    The API key is never written in a file. Name an environment variable with
    api_key_env and the key is read from it.
    """

    def __init__(self, model, base_url=LOCAL_URL, api_key="ollama", api_key_env=None,
                 timeout=120, max_tokens=300, reasoning_effort=None, min_interval=0):
        if api_key_env:
            key = os.environ.get(api_key_env)
            if not key:
                raise ValueError(
                    f"Environment variable {api_key_env} is not set. "
                    f"In PowerShell: $env:{api_key_env} = 'your-key'")
            api_key = key
        self.model = model
        self.base_url = base_url
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort
        self.min_interval = min_interval
        # Hosted APIs rate-limit: let the SDK retry twice. Local Ollama needs no retries.
        retries = 0 if is_local(base_url) else 2
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=retries)

    def wait_turn(self):
        """Keep at least min_interval seconds between calls to the same address."""
        if self.min_interval <= 0:
            return
        gap = time.monotonic() - LAST_CALL.get(self.base_url, -1e9)
        if gap < self.min_interval:
            time.sleep(self.min_interval - gap)
        LAST_CALL[self.base_url] = time.monotonic()

    def complete(self, prompt, system=None):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        args = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": self.max_tokens,
        }
        if self.reasoning_effort:
            args["reasoning_effort"] = self.reasoning_effort

        self.wait_turn()
        start = time.perf_counter()
        resp = self.create_with_fallback(args)
        latency = time.perf_counter() - start
        usage = resp.usage
        return {
            "output": resp.choices[0].message.content or "",
            "latency_s": round(latency, 2),
            "tokens": usage.total_tokens if usage else 0,
        }

    def create_with_fallback(self, args):
        """Some hosted models reject max_tokens, temperature or reasoning_effort. Adapt once for each."""
        for _ in range(4):
            try:
                return self.client.chat.completions.create(**args)
            except Exception as e:
                text = str(e)
                if "max_tokens" in text and "max_tokens" in args:
                    args["max_completion_tokens"] = args.pop("max_tokens")
                elif "temperature" in text and "temperature" in args:
                    args.pop("temperature")
                elif "reasoning_effort" in text and "reasoning_effort" in args:
                    args.pop("reasoning_effort")
                else:
                    raise
        return self.client.chat.completions.create(**args)


def providers_for(suite, model, judge_model):
    """Build the model under test and the judge from a suite's settings.

    base_url / api_key_env             -> the model under test
    judge_base_url / judge_api_key_env -> the judge (defaults to the same as the model)
    max_tokens, reasoning_effort, min_interval apply to both.
    target: rag                        -> the model under test is the RAG app in ragdemo
    """
    if suite.get("target") == "rag":
        from evalforge.rag_target import build_rag

        def make(name, url, s):
            return Provider(model=name, base_url=url, api_key_env=s.get("api_key_env"),
                            max_tokens=s.get("max_tokens", 300))

        return build_rag(suite, model, judge_model, make)

    extra = {
        "max_tokens": suite.get("max_tokens", 300),
        "reasoning_effort": suite.get("reasoning_effort"),
        "min_interval": suite.get("min_interval", 0),
    }
    base_url = suite.get("base_url", LOCAL_URL)
    key_env = suite.get("api_key_env")
    provider = Provider(model=model, base_url=base_url, api_key_env=key_env, **extra)

    if suite.get("judge_base_url"):
        judge = Provider(model=judge_model, base_url=suite.get("judge_base_url"),
                         api_key_env=suite.get("judge_api_key_env"), **extra)
    else:
        judge = Provider(model=judge_model, base_url=base_url, api_key_env=key_env, **extra)
    return provider, judge