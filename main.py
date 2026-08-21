"""
main.py

THE ENTRYPOINT. Backend-only CLI: describe what you want in plain
English, get back N synthetic claim PDFs on disk.

    python main.py

Example requests:
    "give me 2 medical claim PDFs with high billed amounts"
    "generate an auto insurance claim for a rear-end collision"
    "3 life insurance claims, all denied"
"""

import asyncio

from config import PATH_OUTPUT, logger
from pipeline import agenerate_from_request

BANNER = """
==========================================
  ClaimDocGen - Synthetic Claim PDF Generator
==========================================
Describe what you want in plain English, e.g.:
  "2 medical claim PDFs with high billed amounts"
  "an auto insurance claim for a rear-end collision"
  "3 life insurance claims, all denied"

Type 'quit' to exit.
==========================================
"""


async def amain():
    print(BANNER)
    while True:
        user_request = input("Request> ").strip()
        if user_request.lower() in ("quit", "exit"):
            break
        if not user_request:
            continue

        logger.info(f"[cli] request: {user_request}")
        try:
            output_paths = await agenerate_from_request(user_request)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[cli] request failed: {exc}")
            print(f"Something went wrong generating that: {exc}\n")
            continue

        print(f"\nGenerated {len(output_paths)} PDF(s) in {PATH_OUTPUT}:")
        for path in output_paths:
            print(f"  - {path}")
        print()


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
