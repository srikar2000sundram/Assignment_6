"""Command line: ``incident-router "checkout fails for about 300 customers since 45 minutes"``.

Add ``--no-llm`` to use the keyword router only (no key, no internet). ``--examples`` runs the five reference
incidents and writes ``traces/reference-incidents.md`` (use it with your real model for the submission).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from .factory import build_service
from .settings import ROOT, Settings, get_settings

EXAMPLES = [
    ("E1 Payments, serious and ongoing", "Customers say checkout fails with 'payment declined', about 300 customers, started 45 minutes ago. One wrote from jane.doe@example.com and card 4111 1111 1111 1111."),
    ("E2 Search, small and new", "Search shows no results for some products, maybe 20 customers, just noticed 5 minutes ago."),
    ("E3 Login, large and long", "Thousands of customers cannot log in, error 503, going on for 2 hours. Call me on +91 98765 43210."),
    ("E4 Delivery, medium", "About 150 customers say their tracking page shows no updates, since 30 minutes."),
    ("E5 Unclear, unknown team", "The cafeteria coffee machine is broken."),
]


async def run_examples(settings: Settings) -> str:
    service = build_service(settings)
    parts = [f"# Reference incidents\n\nModel: `{settings.llm_model if settings.use_llm else 'none (keyword router)'}`\n"]
    for title, message in EXAMPLES:
        parts.append(f"## {title}\n\n**Input:** {message}\n\n```text\n{await service.reply(message)}\n```\n")
    return "\n".join(parts)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # models may reply with emoji; Windows consoles default to a narrow encoding
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="ShopNow incident router")
    parser.add_argument("message", nargs="?", help="what the front desk knows, in a sentence")
    parser.add_argument("--no-llm", action="store_true", help="use the keyword router only")
    parser.add_argument("--examples", action="store_true", help="run the five reference incidents and save the trace")
    args = parser.parse_args()
    settings = get_settings().model_copy(update={"use_llm": False} if args.no_llm else {})
    if args.examples:
        text = asyncio.run(run_examples(settings))
        out = ROOT / "traces" / "reference-incidents.md"
        out.write_text(text, encoding="utf-8")
        print(text)
        print(f"Saved to {out}", file=sys.stderr)
        return
    if not args.message:
        parser.error("give a message, or use --examples")
    print(asyncio.run(build_service(settings).reply(args.message)))


if __name__ == "__main__":
    main()
