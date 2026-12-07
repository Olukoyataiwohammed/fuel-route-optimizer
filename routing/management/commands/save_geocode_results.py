
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from routing.models import FuelStation


class Command(BaseCommand):
    help = "Save Census geocoding results into the fuel station database"

    def handle(self, *args, **options):
        input_file = Path("fuel_data/geocode-results.csv")

        if not input_file.exists():
            raise CommandError(f"File not found: {input_file}")

        stations = {
            str(station.id): station
            for station in FuelStation.objects.all()
        }

        updates = []
        matched = 0
        unmatched = 0
        invalid = 0

        with input_file.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:
            reader = csv.reader(file)

            for row in reader:
                if len(row) < 6:
                    invalid += 1
                    continue

                station = stations.get(row[0].strip())

                if station is None:
                    invalid += 1
                    continue

                if row[2].strip().lower() != "match":
                    unmatched += 1
                    continue

                try:
                    # Census returns coordinates as longitude,latitude.
                    longitude, latitude = map(
                        float,
                        row[5].split(",", 1)
                    )

                    if not (
                        -180 <= longitude <= 180
                        and -90 <= latitude <= 90
                    ):
                        raise ValueError("Invalid coordinates")

                except (ValueError, IndexError):
                    invalid += 1
                    continue

                station.longitude = longitude
                station.latitude = latitude

                updates.append(station)
                matched += 1

        with transaction.atomic():
            FuelStation.objects.bulk_update(
                updates,
                ["latitude", "longitude"],
                batch_size=500,
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nCoordinates saved successfully!\n"
                f"Matched stations: {matched}\n"
                f"Unmatched stations: {unmatched}\n"
                f"Invalid rows: {invalid}\n"
                f"Database updates: {len(updates)}"
            )
        )
