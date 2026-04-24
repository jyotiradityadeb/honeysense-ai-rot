
import asyncio
import httpx

BASE = "http://127.0.0.1:8000"


async def run_scenario(client: httpx.AsyncClient, name: str):
    resp = await client.post(f"{BASE}/demo/scenario", json={"name": name})
    resp.raise_for_status()
    body = resp.json()
    snap = body["snapshot"]
    print(
        f"{name:>16} | risk={snap['risk']:.3f} | level={snap['risk_level']:<8} | top={', '.join(snap['top_factors'])}"
    )


async def main():
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(f"{BASE}/reset")
        print("HoneySense deterministic demo run")
        print("-" * 96)
        for scenario in [
            "normal_human",
            "appflow_anomaly",
            "suspicious_bot",
            "honeypot_trigger",
            "risk_escalation",
        ]:
            await run_scenario(client, scenario)


if __name__ == "__main__":
    asyncio.run(main())
