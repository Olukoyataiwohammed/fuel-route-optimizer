
import csv
from pathlib import Path

from django.core.management.base import BaseCommand
from routing.models import FuelStation


class Command(BaseCommand):
    help = "Export fuel station addresses for Census batch geocoding"

    def handle(self, *args, **options):
        output_dir = Path("fuel_data")
        output_dir.mkdir(exist_ok=True)

        output_file = output_dir / "stations-to-geocode.csv"

        stations = FuelStation.objects.filter(
            latitude__isnull=True,
            longitude__isnull=True,
        ).order_by("id")

        exported = 0

        with output_file.open(
            "w",
            encoding="utf-8",
            newline=""
        ) as file:
            writer = csv.writer(file)

            for station in stations:
                writer.writerow([
                    station.id,
                    station.address,
                    station.city,
                    station.state,
                    "",
                ])
                exported += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {exported} station addresses.\n"
                f"File: {output_file}"
            )
        )
