
from math import asin, cos, radians, sin, sqrt

from routing.models import FuelStation


# Vehicle specifications
MAX_RANGE_MILES = 500
FUEL_EFFICIENCY_MPG = 10
TANK_CAPACITY_GALLONS = 50

MILES_PER_DEGREE = 69.0
DISTANCE_EPSILON = 0.001


def haversine_miles(lat1, lon1, lat2, lon2):
    """Calculate distance between two geographic coordinates."""

    lat1, lon1, lat2, lon2 = map(
        radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    return 3958.8 * 2 * asin(sqrt(a))


def get_route_length_miles(route_geometry):
    """Calculate approximate route length from GeoJSON coordinates."""

    coordinates = route_geometry.get("coordinates", [])

    if len(coordinates) < 2:
        raise ValueError("Invalid route geometry.")

    total_distance = 0.0

    for index in range(len(coordinates) - 1):
        lon1, lat1 = coordinates[index]
        lon2, lat2 = coordinates[index + 1]

        total_distance += haversine_miles(
            lat1, lon1, lat2, lon2
        )

    return total_distance


def find_stations_near_route(route_geometry, corridor_miles=10):
    """
    Find geocoded fuel stations near a GeoJSON route.

    Returns station information, representative fuel prices,
    approximate route progress, and distance from the route.
    """

    coordinates = route_geometry.get("coordinates", [])

    if len(coordinates) < 2:
        return []

    segments = []
    cumulative_distance = 0.0

    for index in range(len(coordinates) - 1):
        lon1, lat1 = coordinates[index]
        lon2, lat2 = coordinates[index + 1]

        segment_length = haversine_miles(
            lat1, lon1, lat2, lon2
        )

        segments.append({
            "lon1": lon1,
            "lat1": lat1,
            "lon2": lon2,
            "lat2": lat2,
            "length": segment_length,
            "start_distance": cumulative_distance,
        })

        cumulative_distance += segment_length

    stations = (
        FuelStation.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False,
            prices__isnull=False,
        )
        .distinct()
        .prefetch_related("prices")
    )

    results = []

    for station in stations:
        best_distance = float("inf")
        best_progress = None

        for segment in segments:
            lat_reference = radians(
                (segment["lat1"] + segment["lat2"]) / 2
            )

            x1 = (
                segment["lon1"]
                * MILES_PER_DEGREE
                * cos(lat_reference)
            )
            y1 = segment["lat1"] * MILES_PER_DEGREE

            x2 = (
                segment["lon2"]
                * MILES_PER_DEGREE
                * cos(lat_reference)
            )
            y2 = segment["lat2"] * MILES_PER_DEGREE

            px = (
                station.longitude
                * MILES_PER_DEGREE
                * cos(lat_reference)
            )
            py = station.latitude * MILES_PER_DEGREE

            dx = x2 - x1
            dy = y2 - y1

            segment_squared = dx * dx + dy * dy

            if segment_squared == 0:
                t = 0.0
            else:
                t = (
                    (px - x1) * dx + (py - y1) * dy
                ) / segment_squared

                t = max(0.0, min(1.0, t))

            nearest_x = x1 + t * dx
            nearest_y = y1 + t * dy

            distance = sqrt(
                (px - nearest_x) ** 2
                + (py - nearest_y) ** 2
            )

            if distance < best_distance:
                best_distance = distance

                best_progress = (
                    segment["start_distance"]
                    + t * segment["length"]
                )

        if best_distance > corridor_miles:
            continue

        prices = sorted(
            float(price.retail_price)
            for price in station.prices.all()
            if price.retail_price > 0
        )

        if not prices:
            continue

        # Median price: the CSV has no reliable price-date field.
        middle = len(prices) // 2

        if len(prices) % 2:
            representative_price = prices[middle]
        else:
            representative_price = (
                prices[middle - 1] + prices[middle]
            ) / 2

        results.append({
            "station_id": station.id,
            "name": station.name,
            "address": station.address,
            "city": station.city,
            "state": station.state,
            "latitude": station.latitude,
            "longitude": station.longitude,
            "price_per_gallon": round(
                representative_price, 3
            ),
            "route_distance_miles": round(
                best_progress, 2
            ),
            "distance_from_route_miles": round(
                best_distance, 2
            ),
        })

    return sorted(
        results,
        key=lambda station: station["route_distance_miles"],
    )


def build_optimization_result(
    route_distance_miles,
    initial_fuel_gallons,
    total_gallons_purchased,
    total_fuel_cost,
    fuel_stops,
    fuel_remaining,
):
    """Build the final optimisation response."""

    return {
        "route_distance_miles": round(
            route_distance_miles, 2
        ),
        "fuel_efficiency_mpg": FUEL_EFFICIENCY_MPG,
        "maximum_range_miles": MAX_RANGE_MILES,
        "tank_capacity_gallons": TANK_CAPACITY_GALLONS,
        "initial_fuel_gallons": round(
            initial_fuel_gallons, 3
        ),
        "total_gallons_purchased": round(
            total_gallons_purchased, 3
        ),
        "total_fuel_cost": round(total_fuel_cost, 2),
        "stops_count": len(fuel_stops),
        "fuel_stops": fuel_stops,
        "remaining_fuel_gallons": round(
            fuel_remaining, 3
        ),
    }


def optimize_fuel_stops(
    stations,
    route_distance_miles,
    initial_fuel_gallons=50,
):
    """
    Calculate cost-conscious fuel stops along a linear route.

    Assumptions:
    - Starting fuel is free and already in the vehicle.
    - Tank capacity is 50 gallons.
    - Fuel efficiency is 10 MPG.
    - Maximum range is 500 miles.
    - Fuel prices remain constant during the calculation.
    - Stations are represented by their progress along the route.
    - Fuel can be purchased in fractional gallons.

    Uses a price-aware greedy strategy.
    """

    route_distance_miles = float(route_distance_miles)
    initial_fuel_gallons = float(initial_fuel_gallons)

    if route_distance_miles <= 0:
        raise ValueError(
            "Route distance must be greater than zero."
        )

    if not (
        0 < initial_fuel_gallons <= TANK_CAPACITY_GALLONS
    ):
        raise ValueError(
            "Initial fuel must be greater than zero "
            "and cannot exceed tank capacity."
        )

    # Validate and sort stations.
    valid_stations = []

    for station in stations:
        position = float(station["route_distance_miles"])
        price = float(station["price_per_gallon"])

        if price <= 0:
            continue

        if not 0 < position < route_distance_miles:
            continue

        valid_stations.append({
            **station,
            "route_distance_miles": position,
            "price_per_gallon": price,
        })

    valid_stations.sort(
        key=lambda station: station["route_distance_miles"]
    )

    current_position = 0.0
    fuel_remaining = initial_fuel_gallons

    total_gallons_purchased = 0.0
    total_fuel_cost = 0.0

    fuel_stops = []

    def purchase_fuel(station, gallons):
        """Purchase fuel at the station currently occupied."""

        nonlocal fuel_remaining
        nonlocal total_gallons_purchased
        nonlocal total_fuel_cost

        gallons = max(0.0, gallons)

        available_capacity = (
            TANK_CAPACITY_GALLONS - fuel_remaining
        )

        gallons = min(gallons, available_capacity)

        if gallons <= DISTANCE_EPSILON:
            return

        cost = gallons * station["price_per_gallon"]

        fuel_remaining += gallons
        total_gallons_purchased += gallons
        total_fuel_cost += cost

        fuel_stops.append({
            "station_id": station["station_id"],
            "name": station["name"],
            "address": station["address"],
            "city": station["city"],
            "state": station["state"],
            "latitude": station["latitude"],
            "longitude": station["longitude"],
            "route_distance_miles": round(
                station["route_distance_miles"], 2
            ),
            "price_per_gallon": round(
                station["price_per_gallon"], 3
            ),
            "gallons_purchased": round(gallons, 3),
            "fuel_cost": round(cost, 2),
        })

    def drive_to(target_position):
        """Move along the route and deduct fuel consumed."""

        nonlocal current_position
        nonlocal fuel_remaining

        distance = target_position - current_position

        if distance < -DISTANCE_EPSILON:
            raise ValueError("Cannot travel backwards along the route.")

        fuel_needed = distance / FUEL_EFFICIENCY_MPG

        if fuel_needed > fuel_remaining + DISTANCE_EPSILON:
            raise ValueError(
                "Insufficient fuel to reach the next location."
            )

        fuel_remaining = max(
            0.0,
            fuel_remaining - fuel_needed,
        )

        current_position = target_position

    # No fuel stop is necessary if the starting tank
    # can cover the entire journey.
    if (
        route_distance_miles
        <= initial_fuel_gallons * FUEL_EFFICIENCY_MPG
        + DISTANCE_EPSILON
    ):
        fuel_remaining -= (
            route_distance_miles / FUEL_EFFICIENCY_MPG
        )

        return build_optimization_result(
            route_distance_miles,
            initial_fuel_gallons,
            total_gallons_purchased,
            total_fuel_cost,
            fuel_stops,
            fuel_remaining,
        )

    # Find stations reachable using the initial fuel.
    initial_range = (
        initial_fuel_gallons * FUEL_EFFICIENCY_MPG
    )

    first_reachable = [
        station
        for station in valid_stations
        if station["route_distance_miles"]
        <= initial_range + DISTANCE_EPSILON
    ]

    if not first_reachable:
        raise ValueError(
            "No fuel station is reachable from the starting "
            "location with the available initial fuel."
        )

    # The starting fuel is already paid for.
    # Choose the cheapest reachable station to begin purchases.
    current_station = min(
        first_reachable,
        key=lambda station: (
            station["price_per_gallon"],
            station["route_distance_miles"],
        ),
    )

    drive_to(current_station["route_distance_miles"])

    while True:

        remaining_distance = (
            route_distance_miles - current_position
        )

        fuel_range = (
            fuel_remaining * FUEL_EFFICIENCY_MPG
        )

        # Finish without purchasing if current fuel is sufficient.
        if remaining_distance <= fuel_range + DISTANCE_EPSILON:
            break

        # If a full tank can reach the destination,
        # purchase only enough fuel to complete the trip.
        if remaining_distance <= MAX_RANGE_MILES:
            gallons_needed = (
                remaining_distance / FUEL_EFFICIENCY_MPG
            )

            purchase_fuel(
                current_station,
                gallons_needed - fuel_remaining,
            )

            drive_to(route_distance_miles)
            break

        # Identify stations reachable with a full tank.
        full_tank_reach = current_position + MAX_RANGE_MILES

        reachable_stations = [
            station
            for station in valid_stations
            if (
                station["route_distance_miles"]
                > current_position + DISTANCE_EPSILON
                and station["route_distance_miles"]
                <= full_tank_reach + DISTANCE_EPSILON
            )
        ]

        if not reachable_stations:
            raise ValueError(
                "Route is infeasible with the available "
                "fuel stations. No station is reachable after "
                f"mile {current_position:.2f}."
            )

        # Find the nearest station selling cheaper fuel.
        cheaper_stations = [
            station
            for station in reachable_stations
            if (
                station["price_per_gallon"]
                < current_station["price_per_gallon"]
            )
        ]

        if cheaper_stations:

            target = min(
                cheaper_stations,
                key=lambda station: station["route_distance_miles"],
            )

            distance_to_target = (
                target["route_distance_miles"] - current_position
            )

            gallons_needed = (
                distance_to_target / FUEL_EFFICIENCY_MPG
            )

            # Purchase only enough to reach the cheaper station.
            gallons_to_buy = max(
                0.0,
                gallons_needed - fuel_remaining,
            )

            purchase_fuel(current_station, gallons_to_buy)

        else:

            # No cheaper station is reachable.
            # Fill up at the current station.
            gallons_to_buy = (
                TANK_CAPACITY_GALLONS - fuel_remaining
            )

            purchase_fuel(current_station, gallons_to_buy)

            # Travel to the farthest reachable station.
            target = max(
                reachable_stations,
                key=lambda station: station["route_distance_miles"],
            )

        drive_to(target["route_distance_miles"])

        current_station = target

    return build_optimization_result(
        route_distance_miles,
        initial_fuel_gallons,
        total_gallons_purchased,
        total_fuel_cost,
        fuel_stops,
        fuel_remaining,
    )
