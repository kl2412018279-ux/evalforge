import time
from openai import OpenAI


class Provider:
    """Any OpenAI-compatible endpoint (Ollama, OpenAI, Groq, etc.)."""

    def __init__(self, model, base_url="http://localhost:11434/v1", api_key="ollama",
                 timeout=120, max_tokens=300):
        self.model = model
        self.max_tokens = max_tokens
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=0)

    def complete(self, prompt, system=None):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        start = time.perf_counter()
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0,
            max_tokens=self.max_tokens,
        )
        latency = time.perf_counter() - start
        usage = resp.usage
        choice = resp.choices[0]
        return {
            "output": choice.message.content or "",
            "latency_s": round(latency, 2),
            "tokens": usage.total_tokens if usage else 0,
        }
