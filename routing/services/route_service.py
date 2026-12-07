
import requests

from django.conf import settings


OSRM_BASE_URL = "https://router.project-osrm.org"


class RouteServiceError(Exception):
    pass


def get_route(start_lat, start_lon, end_lat, end_lon):
    """
    Calculate a driving route between two coordinates.

    Coordinates are supplied as latitude and longitude.
    OSRM expects longitude,latitude.
    """

    coordinates = (
        f"{start_lon},{start_lat};"
        f"{end_lon},{end_lat}"
    )

    url = (
        f"{OSRM_BASE_URL}/route/v1/driving/"
        f"{coordinates}"
    )

    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

    except requests.RequestException as exc:
        raise RouteServiceError(
            f"Could not connect to routing service: {exc}"
        )

    if data.get("code") != "Ok" or not data.get("routes"):
        raise RouteServiceError(
            f"No driving route found: {data.get('code', 'Unknown error')}"
        )

    route = data["routes"][0]

    distance_meters = route["distance"]
    duration_seconds = route["duration"]

    return {
        "distance_miles": round(
            distance_meters / 1609.344, 2
        ),
        "distance_km": round(
            distance_meters / 1000, 2
        ),
        "duration_hours": round(
            duration_seconds / 3600, 2
        ),
        "geometry": route["geometry"],
    }
