import asyncio
import os
import sys
from datetime import date

import aiohttp

from ticketbot.providers.yamal_websky import TicketProviderError, YamalWebSkyProvider


WORKER_URL = "https://yamal-ticket-monitor.yamal-ticket-monitor.workers.dev"


async def run() -> None:
    shared_secret = os.environ.get("MONITOR_SHARED_SECRET", "")
    if not shared_secret:
        raise RuntimeError("MONITOR_SHARED_SECRET is not configured")

    headers = {"Authorization": f"Bearer {shared_secret}"}
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            f"{WORKER_URL}/monitor/searches", headers=headers
        ) as response:
            response.raise_for_status()
            searches = (await response.json()).get("searches") or []

        target = {
            "origin_code": os.environ.get("MONITOR_ORIGIN_CODE", "").strip().upper(),
            "destination_code": os.environ.get("MONITOR_DESTINATION_CODE", "").strip().upper(),
            "travel_date": os.environ.get("MONITOR_TRAVEL_DATE", "").strip(),
        }
        if any(target.values()):
            if not all(target.values()):
                raise RuntimeError("All three target search fields are required")
            if target not in searches:
                raise RuntimeError("The target route has no active subscription")
            searches = [target]

        if not searches:
            print("No active searches")
            return

        snapshots = []
        failures = 0
        async with YamalWebSkyProvider() as provider:
            for search in searches:
                try:
                    result = await provider.search(
                        origin_code=search["origin_code"],
                        destination_code=search["destination_code"],
                        travel_date=date.fromisoformat(search["travel_date"]),
                    )
                except TicketProviderError as exc:
                    failures += 1
                    print(
                        "Search failed for "
                        f"{search['origin_code']} → {search['destination_code']} "
                        f"{search['travel_date']}: {exc}",
                        file=sys.stderr,
                    )
                    continue
                snapshots.append({
                    **search,
                    "available": result.available,
                    "min_price_rub": result.min_price_rub,
                    "seats_left": result.seats_left,
                })

        if failures and not snapshots:
            raise RuntimeError("All WebSky searches failed")

        async with session.post(
            f"{WORKER_URL}/monitor/snapshots",
            headers=headers,
            json={"snapshots": snapshots},
        ) as response:
            response.raise_for_status()
            outcome = await response.json()

    print(
        f"Checked {len(snapshots)} route-date searches; "
        f"{failures} failed; applied {outcome.get('processed', 0)} snapshots"
    )


if __name__ == "__main__":
    asyncio.run(run())
