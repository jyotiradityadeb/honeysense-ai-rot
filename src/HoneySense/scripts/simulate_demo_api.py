import argparse
import asyncio
from typing import List

import httpx


DEFAULT_SEQUENCE = [
    "normal_human",
    "suspicious_bot",
    "honeypot_trigger",
    "appflow_anomaly",
    "risk_escalation",
]


async def run(base_url: str, sequence: List[str], reset_first: bool):
    async with httpx.AsyncClient(timeout=10.0) as client:
        if reset_first:
            await client.post(f"{base_url}/reset")
        for name in sequence:
            r = await client.post(f"{base_url}/demo/scenario", json={"name": name})
            r.raise_for_status()
            body = r.json()
            snap = body["snapshot"]
            print(f"{name:>16}: {snap['risk']:.3f} ({snap['risk_level']})")

        r = await client.get(f"{base_url}/events", params={"limit": 10})
        r.raise_for_status()
        print("\nRecent events:")
        for ev in r.json()["events"]:
            print(f"- [{ev['severity']}] {ev['message']}")


def parse_args():
    p = argparse.ArgumentParser(description="Simulate HoneySense demo scenarios via API.")
    p.add_argument("--base-url", default="http://127.0.0.1:8000")
    p.add_argument("--no-reset", action="store_true", help="Do not reset session before running scenarios.")
    p.add_argument(
        "--scenario",
        action="append",
        dest="scenarios",
        help="Scenario to run. Repeat multiple times for a custom sequence.",
    )
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    selected = args.scenarios or DEFAULT_SEQUENCE
    asyncio.run(run(args.base_url, selected, reset_first=not args.no_reset))
