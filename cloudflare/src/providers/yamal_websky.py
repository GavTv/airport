import json
import random
import uuid

from workers import fetch


GRAPHQL_URL = "https://yc.websky.aero/graphql/query/nemo"
RUN_SEARCH = """
mutation RunSearch($params: AviaSearchParameters!) {
  RunGeneralSearch(parameters: $params) { id }
}
"""
SEARCH_RESULTS = """
query SearchResults($id: ID!) {
  SearchResult(id: $id) {
    flightDirections {
      legs {
        segments { segment { lowestPriceClassSeatsLeft } }
        pricesForFareGroups { prices { price { amount currency } } }
      }
    }
  }
}
"""


class WebSkyProvider:
    def __init__(self):
        self.access_token = None
        self.cookies = None

    async def graphql(self, query: str, variables: dict | None = None) -> dict:
        headers = {
            "Origin": "https://yamalaero.ru",
            "Referer": "https://yamalaero.ru/booking/",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/158.0.0.0 Safari/537.36"
            ),
            "Accept": "*/*",
            "Content-Type": "application/json",
            "Accept-Language": "ru",
            "sec-ch-ua": (
                '"Chromium";v="158", "Not.A/Brand";v="24", '
                '"Google Chrome";v="158"'
            ),
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "X-Currency": "RUB",
            "X-EventId": str(uuid.uuid4()),
            "requestUID": str(
                2_161_571 * int(0x267A04E * random.random()) + 0xB3A73CE2FF2
            ),
        }
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        if self.cookies:
            headers["Cookie"] = self.cookies
        response = await fetch(
            GRAPHQL_URL,
            method="POST",
            headers=headers,
            body=json.dumps({"query": query, "variables": variables or {}}),
        )
        if response.status >= 400:
            raise RuntimeError(f"WebSky returned HTTP {response.status}")
        token = response.headers.get("X-Token")
        if token:
            self.access_token = token
        try:
            cookies = response.headers.getSetCookie()
            pairs = [str(cookie).split(";", 1)[0] for cookie in cookies]
            if pairs:
                self.cookies = "; ".join(pairs)
        except Exception:
            pass
        payload = await response.json()
        if payload.get("errors"):
            raise RuntimeError("WebSky GraphQL reported an error")
        if not isinstance(payload.get("data"), dict):
            raise RuntimeError("WebSky returned malformed data")
        return payload["data"]

    async def search(self, origin: str, destination: str, travel_date: str) -> dict:
        await self.graphql("{ __typename }")
        parameters = {
            "promotionCode": "",
            "segments": [{
                "date": travel_date,
                "departure": {"iata": origin},
                "arrival": {"iata": destination},
            }],
            "passengers": [{
                "passengerType": "ADT",
                "extendedPassengerType": None,
                "count": 1,
            }],
            "currency": "RUB",
            "ffpMode": False,
        }
        result = await self.graphql(RUN_SEARCH, {"params": parameters})
        search_id = (result.get("RunGeneralSearch") or {}).get("id")
        if not search_id:
            raise RuntimeError("WebSky did not return a search identifier")
        result_data = await self.graphql(SEARCH_RESULTS, {"id": search_id})
        search_result = result_data.get("SearchResult")
        if not isinstance(search_result, dict):
            raise RuntimeError("WebSky did not return search results")

        offers = []
        directions = search_result.get("flightDirections")
        if not isinstance(directions, list):
            raise RuntimeError("WebSky returned malformed flight results")
        if not directions:
            return {"available": False, "min_price_rub": None, "seats_left": 0}
        for direction in directions:
            for leg in direction.get("legs") or []:
                leg_prices = []
                for fare in leg.get("pricesForFareGroups") or []:
                    for offer in fare.get("prices") or []:
                        price = offer.get("price") or {}
                        if price.get("amount") is not None and price.get("currency") == "RUB":
                            leg_prices.append(round(float(price["amount"])))
                if not leg_prices:
                    continue
                counts = [
                    segment.get("segment", {}).get("lowestPriceClassSeatsLeft")
                    for segment in leg.get("segments") or []
                ]
                known_counts = [int(value) for value in counts if value is not None]
                route_seats = min(known_counts) if known_counts else None
                if route_seats is None or route_seats > 0:
                    offers.extend((price, route_seats) for price in leg_prices)
        if not offers:
            raise RuntimeError(
                "WebSky returned no priced offers; treating the search as inconclusive"
            )
        min_price = min(price for price, _ in offers)
        cheapest_offer_seats = [
            seats for price, seats in offers if price == min_price and seats is not None
        ]
        return {
            "available": True,
            "min_price_rub": min_price,
            "seats_left": max(cheapest_offer_seats) if cheapest_offer_seats else None,
        }
