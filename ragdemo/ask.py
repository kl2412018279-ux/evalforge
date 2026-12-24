import argparse
import sys
from evalforge.provider import Provider
from ragdemo.app import Embedder, RagApp


def format_hits(hits, show_chunks=False):
    """One line per retrieved piece. With show_chunks, also print the text the model was given."""
    lines = []
    for i, hit in enumerate(hits, start=1):
        lines.append(f"  [{i}] {hit.get('source')} (score {hit.get('score'):.2f})")
        if show_chunks:
            for text_line in hit.get("text").splitlines():
                lines.append("      | " + text_line)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Ask the PKFZ policy assistant a question")
    parser.add_argument("question")
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--docs", default="ragdemo/docs")
    parser.add_argument("--chunks", action="store_true", help="Also print the text that was retrieved")
    args = parser.parse_args()
    app = RagApp(Provider(model=args.model), Embedder(), args.docs)
    print(format_hits(app.retrieve(args.question), args.chunks))
    print()
    print(app.answer(args.question).get("output"))
    return 0


if __name__ == "__main__":
    sys.exit(main())