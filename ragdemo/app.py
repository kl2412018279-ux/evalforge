import math
import os
import time

LOCAL_URL = "http://localhost:11434/v1"

DEFAULT_SYSTEM = (
    "You are the PKFZ vehicle policy assistant. Answer the question using only the "
    "context provided. Keep the answer short. If the context does not contain the "
    "answer, say: I don't know based on the policy documents."
)


def split_text(text, max_chars=500):
    """Split into paragraph-sized pieces, merging short paragraphs up to max_chars."""
    paragraphs = tuple(p.strip() for p in text.split("\n\n") if p.strip())
    pieces = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > max_chars:
            pieces.append(current)
            current = paragraph
        else:
            current = current + "\n\n" + paragraph if current else paragraph
    if current:
        pieces.append(current)
    return tuple(pieces)


def load_chunks(folder, max_chars=500):
    """Read every .md file in a folder. Each chunk remembers its file and starts with the document title."""
    chunks = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        title = ""
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        for piece in split_text(text, max_chars):
            if piece.startswith("# ") and "\n" not in piece:
                continue
            body = piece if piece.startswith("# ") else (title + "\n" + piece if title else piece)
            chunks.append({"source": name, "text": body})
    return tuple(chunks)


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 0.0 if norm == 0 else dot / norm


class Embedder:
    """Turns text into numbers using an OpenAI-compatible embeddings endpoint (Ollama by default)."""

    def __init__(self, model="nomic-embed-text", base_url=LOCAL_URL, client=None):
        if client is None:
            from openai import OpenAI
            client = OpenAI(base_url=base_url, api_key="ollama", timeout=120, max_retries=0)
        self.model = model
        self.client = client

    def embed(self, texts, prefix):
        resp = self.client.embeddings.create(model=self.model, input=[prefix + t for t in texts])
        return tuple(tuple(item.embedding) for item in resp.data)

    def embed_documents(self, texts):
        return self.embed(texts, "search_document: ")

    def embed_query(self, text):
        return self.embed((text,), "search_query: ")[0]


def build_prompt(question, hits):
    parts = []
    for i, hit in enumerate(hits, start=1):
        parts.append(f"[{i}] (source: {hit.get('source')})\n{hit.get('text')}")
    context = "\n\n".join(parts) if parts else "(no context found)"
    return f"Context:\n{context}\n\nQuestion: {question}"


class RagApp:
    def __init__(self, chat, embedder, docs_dir, top_k=3, min_score=0.0):
        self.chat = chat
        self.embedder = embedder
        self.top_k = top_k
        self.min_score = min_score
        self.chunks = load_chunks(docs_dir)
        if not self.chunks:
            raise ValueError(f"No .md documents found in {docs_dir}")
        self.vectors = embedder.embed_documents(tuple(c.get("text") for c in self.chunks))

    def retrieve(self, question):
        query = self.embedder.embed_query(question)
        scored = sorted(
            ((cosine(query, vec), chunk) for vec, chunk in zip(self.vectors, self.chunks)),
            key=lambda pair: pair[0], reverse=True)
        return tuple(
            {"source": chunk.get("source"), "text": chunk.get("text"), "score": score}
            for score, chunk in scored[: self.top_k] if score >= self.min_score)

    def answer(self, question, system=None):
        start = time.perf_counter()
        hits = self.retrieve(question)
        reply = self.chat.complete(build_prompt(question, hits), system or DEFAULT_SYSTEM)
        sources = []
        for hit in hits:
            if hit.get("source") not in sources:
                sources.append(hit.get("source"))
        line = "Retrieved from: " + (", ".join(sources) if sources else "nothing")
        return {
            "output": reply.get("output") + "\n\n" + line,
            "latency_s": round(time.perf_counter() - start, 2),
            "tokens": reply.get("tokens"),
        }