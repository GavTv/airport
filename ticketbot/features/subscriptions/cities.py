from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    code: str
    name: str


CITIES = (
    City("MOW", "Москва"),
    City("SLY", "Салехард"),
    City("NUX", "Новый Уренгой"),
    City("NOJ", "Ноябрьск"),
    City("NYM", "Надым"),
    City("TJM", "Тюмень"),
    City("SVX", "Екатеринбург"),
    City("KZN", "Казань"),
    City("LED", "Санкт-Петербург"),
    City("OVB", "Новосибирск"),
    City("OMS", "Омск"),
)


def city_by_code(code: str) -> City | None:
    return next((city for city in CITIES if city.code == code), None)
