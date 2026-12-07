from django.db import models

# Create your models here.

from django.db import models


class FuelStation(models.Model):
    truckstop_id = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=50)

    # Coordinates will be populated during geocoding
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["state", "city", "name"]

    def __str__(self):
        return f"{self.name} - {self.city}, {self.state}"


class FuelPrice(models.Model):
    station = models.ForeignKey(
        FuelStation,
        on_delete=models.CASCADE,
        related_name="prices"
    )
    rack_id = models.CharField(max_length=100, blank=True)
    retail_price = models.DecimalField(max_digits=8, decimal_places=3)
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["retail_price"]

    def __str__(self):
        return f"{self.station.name}: ${self.retail_price}"
