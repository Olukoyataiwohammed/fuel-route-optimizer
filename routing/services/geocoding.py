
import requests


CENSUS_GEOCODER_URL = (
    "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
)


class GeocodingError(Exception):
    pass


def geocode_address(address):
    """
    Convert a US address into latitude and longitude
    using the US Census Geocoder.
    """

    if not address or not address.strip():
        raise GeocodingError("Please provide a valid US address.")

    params = {
        "address": address.strip(),
        "benchmark": "Public_AR_Current",
        "format": "json",
    }

    try:
        response = requests.get(
            CENSUS_GEOCODER_URL,
            params=params,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

    except requests.RequestException as exc:
        raise GeocodingError(
            f"Unable to contact the Census Geocoder: {exc}"
        )

    except ValueError:
        raise GeocodingError(
            "The Census Geocoder returned an invalid response."
        )

    matches = data.get("result", {}).get("addressMatches", [])

    if not matches:
        raise GeocodingError(
            f"Could not locate this US address: {address}"
        )

    coordinates = matches[0]["coordinates"]

    return {
        "longitude": coordinates["x"],
        "latitude": coordinates["y"],
        "matched_address": matches[0].get("matchedAddress", address),
    }
