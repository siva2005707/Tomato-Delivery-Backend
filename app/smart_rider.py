import math
from datetime import datetime


def calculate_distance(lat1, lon1, lat2, lon2):
    """
    Calculate distance between two GPS coordinates
    using the Haversine formula.

    Returns distance in kilometers.
    """

    earth_radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


def select_best_rider(
    riders,
    restaurant,
    last_offer_times=None
):
    """
    Select the nearest available rider.

    Selection priority:

    1. Shortest distance from restaurant.
    2. Rider who received an offer least recently.
    3. Lowest rider ID if still tied.
    """

    if (
        restaurant.latitude is None
        or restaurant.longitude is None
    ):
        return None

    if last_offer_times is None:
        last_offer_times = {}

    suitable_riders = []

    for rider in riders:

        # Check rider availability.
        if not rider.is_available:
            continue

        # Check GPS coordinates.
        if (
            rider.latitude is None
            or rider.longitude is None
        ):
            continue

        # Reject invalid default GPS coordinates.
        if (
            float(rider.latitude) == -90
            and float(rider.longitude) == -180
        ):
            continue

        # Calculate distance.
        distance = calculate_distance(
            restaurant.latitude,
            restaurant.longitude,
            rider.latitude,
            rider.longitude
        )

        suitable_riders.append(
            (distance, rider)
        )

    if not suitable_riders:
        return None

    # Sort by distance, offer history and rider ID.
    suitable_riders.sort(
        key=lambda item: (
            item[0],
            last_offer_times.get(item[1].id)
            or datetime.min,
            item[1].id
        )
    )

    # Return the best rider.
    return suitable_riders[0][1]