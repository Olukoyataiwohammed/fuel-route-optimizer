
import csv
import io
from pathlib import Path

import requests

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from routing.models import FuelStation


CENSUS_BATCH_URL = (
    "https://geocoding.geo.census.gov/"
    "geocoder/locations/addressbatch"
)


class Command(BaseCommand):
    help = "Geocode fuel stations using the US Census batch geocoder"

    def handle(self, *args, **options):
        input_file = Path("fuel_data/stations-to-geocode.csv")
        output_file = Path("fuel_data/geocode-results.csv")

        if not input_file.exists():
            raise CommandError(
                f"Input file not found: {input_file}"
            )

        self.stdout.write("Submitting station addresses to Census...")

        try:
            with input_file.open("rb") as csv_file:
                response = requests.post(
                    CENSUS_BATCH_URL,
                    data={"benchmark": "Public_AR_Current"},
                    files={
                        "addressFile": (
                            input_file.name,
                            csv_file,
                            "text/csv",
                        )
                    },
                    timeout=300,
                )

            response.raise_for_status()

        except requests.RequestException as exc:
            raise CommandError(f"Census geocoding failed: {exc}")

        output_file.write_text(
            response.text,
            encoding="utf-8",
        )

        stations = {
            str(station.id): station
            for station in FuelStation.objects.all()
        }

        updates = []
        matched = 0
        unmatched = 0

        reader = csv.reader(io.StringIO(response.text))

        for row in reader:
            if len(row) < 7:
                unmatched += 1
                continue

            station = stations.get(row[0])

            if station is None:
                continue

            match_status = row[2].strip().lower()

            if match_status != "match":
                unmatched += 1
                continue

            try:
                longitude = float(row[5])
                latitude = float(row[6])

                if not (-180 <= longitude <= 180):
                    raise ValueError("Invalid longitude")

                if not (-90 <= latitude <= 90):
                    raise ValueError("Invalid latitude")

            except (ValueError, IndexError):
                unmatched += 1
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
                f"Geocoding completed.\n"
                f"Matched stations: {matched}\n"
                f"Unmatched stations: {unmatched}\n"
                f"Results saved to: {output_file}"
            )
        )
