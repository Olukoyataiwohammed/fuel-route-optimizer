
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .serializers import RouteRequestSerializer

from .services.geocoding import (
    geocode_address,
    GeocodingError,
)

from .services.route_service import (
    get_route,
    RouteServiceError,
)

from .services.fuel_optimizer import (
    find_stations_near_route,
    optimize_fuel_stops,
)


@api_view(["POST"])
def optimize_route(request):
    serializer = RouteRequestSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    start_address = serializer.validated_data["start_address"]
    end_address = serializer.validated_data["end_address"]
    initial_fuel = serializer.validated_data["initial_fuel_gallons"]

    try:
        # 1. Geocode addresses
        start_location = geocode_address(start_address)
        end_location = geocode_address(end_address)

        # 2. Calculate driving route
        route = get_route(
            start_lat=start_location["latitude"],
            start_lon=start_location["longitude"],
            end_lat=end_location["latitude"],
            end_lon=end_location["longitude"],
        )

        # 3. Find fuel stations near the route
        nearby_stations = find_stations_near_route(
            route["geometry"],
            corridor_miles=10,
        )

        # 4. Optimize fuel purchases
        fuel_result = optimize_fuel_stops(
            stations=nearby_stations,
            route_distance_miles=route["distance_miles"],
            initial_fuel_gallons=initial_fuel,
        )

        # 5. Build GeoJSON map features
        map_features = [
            {
                "type": "Feature",
                "properties": {
                    "type": "route",
                    "name": "Driving route",
                },
                "geometry": route["geometry"],
            },
            {
                "type": "Feature",
                "properties": {
                    "type": "start",
                    "name": "Starting location",
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        start_location["longitude"],
                        start_location["latitude"],
                    ],
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "type": "destination",
                    "name": "Destination",
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        end_location["longitude"],
                        end_location["latitude"],
                    ],
                },
            },
        ]

        # Add fuel stops to the map
        for stop in fuel_result["fuel_stops"]:
            if stop["latitude"] is None or stop["longitude"] is None:
                continue

            map_features.append({
                "type": "Feature",
                "properties": {
                    "type": "fuel_stop",
                    "station_id": stop["station_id"],
                    "name": stop["name"],
                    "price_per_gallon": stop["price_per_gallon"],
                    "gallons_purchased": stop["gallons_purchased"],
                    "fuel_cost": stop["fuel_cost"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        stop["longitude"],
                        stop["latitude"],
                    ],
                },
            })

        map_data = {
            "type": "FeatureCollection",
            "features": map_features,
        }

        # 6. Return complete response
        return Response(
            {
                "success": True,

                "start": {
                    "address": start_address,
                    "matched_address": start_location["matched_address"],
                    "latitude": start_location["latitude"],
                    "longitude": start_location["longitude"],
                },

                "destination": {
                    "address": end_address,
                    "matched_address": end_location["matched_address"],
                    "latitude": end_location["latitude"],
                    "longitude": end_location["longitude"],
                },

                "route": route,

                "fuel_optimization": fuel_result,

                "fuel_stations_considered": len(nearby_stations),

                "map": map_data,

                "message": "Route and fuel optimization completed successfully.",
            },
            status=status.HTTP_200_OK,
        )

    except GeocodingError as exc:
        return Response(
            {
                "success": False,
                "error": str(exc),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    except RouteServiceError as exc:
        return Response(
            {
                "success": False,
                "error": str(exc),
            },
            status=status.HTTP_502_BAD_GATEWAY,
        )

    except ValueError as exc:
        return Response(
            {
                "success": False,
                "error": str(exc),
            },
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
