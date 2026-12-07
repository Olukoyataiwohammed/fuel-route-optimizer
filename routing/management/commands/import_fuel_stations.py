
import csv
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from routing.models import FuelStation, FuelPrice


US_STATES = {
    "ALABAMA": "AL", "ALASKA": "AK", "ARIZONA": "AZ",
    "ARKANSAS": "AR", "CALIFORNIA": "CA", "COLORADO": "CO",
    "CONNECTICUT": "CT", "DELAWARE": "DE", "FLORIDA": "FL",
    "GEORGIA": "GA", "HAWAII": "HI", "IDAHO": "ID",
    "ILLINOIS": "IL", "INDIANA": "IN", "IOWA": "IA",
    "KANSAS": "KS", "KENTUCKY": "KY", "LOUISIANA": "LA",
    "MAINE": "ME", "MARYLAND": "MD", "MASSACHUSETTS": "MA",
    "MICHIGAN": "MI", "MINNESOTA": "MN", "MISSISSIPPI": "MS",
    "MISSOURI": "MO", "MONTANA": "MT", "NEBRASKA": "NE",
    "NEVADA": "NV", "NEW HAMPSHIRE": "NH", "NEW JERSEY": "NJ",
    "NEW MEXICO": "NM", "NEW YORK": "NY",
    "NORTH CAROLINA": "NC", "NORTH DAKOTA": "ND",
    "OHIO": "OH", "OKLAHOMA": "OK", "OREGON": "OR",
    "PENNSYLVANIA": "PA", "RHODE ISLAND": "RI",
    "SOUTH CAROLINA": "SC", "SOUTH DAKOTA": "SD",
    "TENNESSEE": "TN", "TEXAS": "TX", "UTAH": "UT",
    "VERMONT": "VT", "VIRGINIA": "VA", "WASHINGTON": "WA",
    "WEST VIRGINIA": "WV", "WISCONSIN": "WI",
    "WYOMING": "WY", "DISTRICT OF COLUMBIA": "DC",
}

US_ABBREVIATIONS = set(US_STATES.values())


class Command(BaseCommand):
    help = "Import US fuel stations and prices from a CSV file"

    def add_arguments(self, parser):
        parser.add_argument("csv_file", type=str)

    @transaction.atomic
    def handle(self, *args, **options):
        csv_file = options["csv_file"]

        try:
            file = open(csv_file, mode="r", encoding="utf-8-sig", newline="")
        except OSError as exc:
            raise CommandError(f"Could not open CSV file: {exc}")

        required_columns = {
            "OPIS Truckstop ID",
            "Truckstop Name",
            "Address",
            "City",
            "State",
            "Rack ID",
            "Retail Price",
        }

        imported_stations = 0
        imported_prices = 0
        skipped_rows = 0

        with file:
            reader = csv.DictReader(file)

            if not reader.fieldnames:
                raise CommandError("The CSV file has no header row.")

            missing = required_columns - set(reader.fieldnames)

            if missing:
                raise CommandError(
                    f"Missing CSV columns: {', '.join(sorted(missing))}"
                )

            for row in reader:
                try:
                    truckstop_id = row["OPIS Truckstop ID"].strip()
                    name = row["Truckstop Name"].strip()
                    address = row["Address"].strip()
                    city = row["City"].strip()
                    raw_state = row["State"].strip().upper()
                    rack_id = row["Rack ID"].strip()
                    raw_price = row["Retail Price"].strip()

                    state = US_STATES.get(raw_state, raw_state)

                    if (
                        not truckstop_id
                        or not name
                        or not address
                        or not city
                        or state not in US_ABBREVIATIONS
                    ):
                        skipped_rows += 1
                        continue

                    price = Decimal(raw_price)

                    if not price.is_finite() or price <= 0:
                        skipped_rows += 1
                        continue

                except (KeyError, AttributeError, InvalidOperation, ValueError):
                    skipped_rows += 1
                    continue

                station, created = FuelStation.objects.get_or_create(
                    truckstop_id=truckstop_id,
                    defaults={
                        "name": name,
                        "address": address,
                        "city": city,
                        "state": state,
                    },
                )

                if created:
                    imported_stations += 1

                # Avoid importing the same station/rack/price combination twice.
                _, price_created = FuelPrice.objects.get_or_create(
                    station=station,
                    rack_id=rack_id,
                    retail_price=price,
                )

                if price_created:
                    imported_prices += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Import completed.\n"
                f"New stations: {imported_stations}\n"
                f"New prices: {imported_prices}\n"
                f"Skipped rows: {skipped_rows}"
            )
        )
