# EvalForge 🔥

**Regression testing for LLM applications.** Write test suites in YAML, run them against any OpenAI-compatible model, and fail CI when quality drops.

> Unit tests protect code. EvalForge protects prompts and models.

docs/demo.png

## Why
Changing a prompt or swapping a model can silently break an AI feature. EvalForge makes LLM behaviour testable, measurable and repeatable.

## Features
- ✅ YAML test suites (prompts, system prompts, checks)
- ✅ Scorers: `contains`, `not_contains`, `regex`, `is_json`
- ✅ Latency and token tracking per test
- ✅ Pass/fail threshold with exit code, ready for CI
- ✅ Works with Ollama (local, free), OpenAI, Groq, or any OpenAI-compatible API
- 🚧 LLM-as-judge scoring
- 🚧 Model and prompt A/B comparison
- 🚧 GitHub Action quality gate
- 🚧 Prompt-injection and guardrail test pack

## Baseline suite (all passing)
docs/demo.png


## Quick start
```bash
ollama pull llama3.2
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m evalforge.runner suites/customer_support.yaml
```

## Example suite
```yaml
name: customer-support-bot
model: llama3.2
cases:
  - id: json-output
    prompt: "Return ONLY JSON with keys 'vehicle' and 'date'..."
    checks:
      - { type: is_json }
```

## Architecture
```
suites/*.yaml → runner → provider (OpenAI-compatible) → scorers → report + exit code
```