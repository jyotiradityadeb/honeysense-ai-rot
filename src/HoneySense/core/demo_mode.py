import argparse
import asyncio
from typing import Iterable

import httpx

BASE = "http://127.0.0.1:8000"
SCENARIOS = [
    "normal_human",
    "suspicious_bot",
    "honeypot_trigger",
    "appflow_anomaly",
    "risk_escalation",
]


async def run_sequence(base: str, sequence: Iterable[str], pause: float):
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(f"{base}/reset")
        for name in sequence:
            r = await client.post(f"{base}/demo/scenario", json={"name": name})
            r.raise_for_status()
            snap = r.json()["snapshot"]
            print(f"{name:>16} | risk={snap['risk']:.3f} | level={snap['risk_level']}")
            if pause > 0:
                await asyncio.sleep(pause)

        events = await client.get(f"{base}/events", params={"limit": 8})
        events.raise_for_status()
        print("\nRecent events:")
        for ev in events.json()["events"][:8]:
            print(f"- [{ev['severity']}] {ev['type']}: {ev['message']}")


def parse_args():
    parser = argparse.ArgumentParser(description="Run deterministic HoneySense demo scenarios.")
    parser.add_argument("--base", default=BASE, help="HoneySense API base URL")
    parser.add_argument(
        "--scenario",
        action="append",
        dest="scenarios",
        help="Scenario to run (can be repeated). Defaults to full escalation sequence.",
    )
    parser.add_argument("--pause", type=float, default=0.5, help="Pause in seconds between scenarios")
    return parser.parse_args()


def main():
    args = parse_args()
    sequence = args.scenarios or ["normal_human", "suspicious_bot", "honeypot_trigger", "risk_escalation"]
    asyncio.run(run_sequence(args.base, sequence, args.pause))


if __name__ == "__main__":
    main()
