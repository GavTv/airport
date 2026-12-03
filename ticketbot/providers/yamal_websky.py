"""Read ticket availability and prices from Yamal's public booking flow."""

from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp
import random
import uuid


GRAPHQL_URL = "https://yc.websky.aero/graphql/query/nemo"

_RUN_SEARCH = """
mutation RunSearch($params: AviaSearchParameters!) {
  RunGeneralSearch(parameters: $params) { id }
}
"""

_SEARCH_RESULTS = """
query SearchResults($id: ID!) {
  SearchResult(id: $id) {
    flightDirections {
      legs {
        segments {
          segment {
            lowestPriceClassSeatsLeft
          }
        }
        pricesForFareGroups {
          prices {
            price { amount currency }
          }
        }
      }
    }
  }
}
"""


class TicketProviderError(RuntimeError):
    """The booking website did not provide a complete, usable response."""


@dataclass(frozen=True)
class TicketSnapshot:
    available: bool
    min_price_rub: int | None
    seats_left: int | None


class YamalWebSkyProvider:
    """Use the same session token and cookies as the public booking page."""

    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        self._x_token: str | None = None

    async def __aenter__(self) -> "YamalWebSkyProvider":
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={
                "Origin": "https://yamalaero.ru",
                "Referer": "https://yamalaero.ru/booking/",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/158.0.0.0 Safari/537.36"
                ),
                "Accept": "*/*",
                "Accept-Language": "ru",
                "sec-ch-ua": (
                    '"Chromium";v="158", "Not.A/Brand";v="24", '
                    '"Google Chrome";v="158"'
                ),
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
            },
        )
        await self._graphql("{ __typename }")
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def _graphql(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
        operation_name: str | None = None,
    ) -> dict[str, Any]:
        if self._session is None:
            raise TicketProviderError("Provider session is not open")

        headers = {
            "Content-Type": "application/json",
            "X-Currency": "RUB",
            "X-EventId": str(uuid.uuid4()),
            "requestUID": str(
                2_161_571 * int(0x267A04E * random.random()) + 0xB3A73CE2FF2
            ),
        }
        if self._x_token:
            headers["Authorization"] = f"Bearer {self._x_token}"
        payload = {"query": query, "variables": variables or {}}
        if operation_name:
            payload["operationName"] = operation_name

        try:
            async with self._session.post(
                GRAPHQL_URL,
                json=payload,
                headers=headers,
            ) as response:
                if response.status >= 400:
                    raise TicketProviderError(
                        f"Yamal booking site returned HTTP {response.status}"
                    )
                token = response.headers.get("X-Token")
                if token:
                    self._x_token = token
                payload = await response.json()
        except TicketProviderError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            raise TicketProviderError("Could not read data from Yamal booking site") from exc

        if payload.get("errors"):
            messages = [item.get("message", "GraphQL error") for item in payload["errors"]]
            raise TicketProviderError("Yamal search failed: " + "; ".join(messages))
        data = payload.get("data")
        if not isinstance(data, dict):
            raise TicketProviderError("Yamal returned an unexpected response")
        return data

    async def search(
        self,
        *,
        origin_code: str,
        destination_code: str,
        travel_date: date,
    ) -> TicketSnapshot:
        parameters = {
            "segments": [
                {
                    "date": travel_date.isoformat(),
                    "departure": {"iata": origin_code},
                    "arrival": {"iata": destination_code},
                }
            ],
            "passengers": [
                {
                    "passengerType": "ADT",
                    "extendedPassengerType": None,
                    "count": 1,
                }
            ],
            "currency": "RUB",
            "ffpMode": False,
        }
        search_data = await self._graphql(
            _RUN_SEARCH, {"params": parameters}, "RunSearch"
        )
        result = search_data.get("RunGeneralSearch")
        search_id = result.get("id") if isinstance(result, dict) else None
        if not search_id:
            raise TicketProviderError("Yamal did not return a search identifier")

        result_data = await self._graphql(
            _SEARCH_RESULTS, {"id": search_id}, "SearchResults"
        )
        search_result = result_data.get("SearchResult")
        if not isinstance(search_result, dict):
            raise TicketProviderError("Yamal did not return search results")

        prices: list[int] = []
        available_route_seats: list[int] = []
        directions = search_result.get("flightDirections")
        if not isinstance(directions, list):
            raise TicketProviderError("Yamal returned malformed flight results")
        if not directions:
            raise TicketProviderError(
                "Yamal returned no flight directions; search result is inconclusive"
            )

        for direction in directions:
            for leg in direction.get("legs") or []:
                leg_prices: list[int] = []
                for fare in leg.get("pricesForFareGroups") or []:
                    for offer in fare.get("prices") or []:
                        price = (offer.get("price") or {}).get("amount")
                        currency = (offer.get("price") or {}).get("currency")
                        if price is not None and currency == "RUB":
                            leg_prices.append(round(float(price)))
                if not leg_prices:
                    continue
                seat_counts = [
                    segment.get("segment", {}).get("lowestPriceClassSeatsLeft")
                    for segment in leg.get("segments") or []
                ]
                known_counts = [int(value) for value in seat_counts if value is not None]
                route_seats = min(known_counts) if known_counts else None
                if route_seats is None or route_seats > 0:
                    prices.extend(leg_prices)
                    if route_seats is not None:
                        available_route_seats.append(route_seats)

        is_available = bool(prices)
        if not is_available:
            raise TicketProviderError(
                "Yamal returned no priced offers; search result is inconclusive"
            )
        return TicketSnapshot(
            available=is_available,
            min_price_rub=min(prices) if prices else None,
            seats_left=max(available_route_seats) if available_route_seats else None,
        )
