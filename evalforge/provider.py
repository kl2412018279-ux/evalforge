import time
from openai import OpenAI

class Provider:
    """Any OpenAI-compatible endpoint (Ollama, OpenAI, Groq, etc.)."""
    def __init__(self, model: str, base_url: str = "http://localhost:11434/v1", api_key: str = "ollama"):
        self.model = model
        self.client = OpenAI(base_url=base_url, api_key=api_key)

    def complete(self, prompt: str, system: str | None = None) -> dict:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        start = time.perf_counter()
        resp = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0)
        latency = time.perf_counter() - start
        usage = resp.usage
        return {
            "output": resp.choices[0].message.content or "",
            "latency_s": round(latency, 2),
            "tokens": (usage.total_tokens if usage else 0),
        }