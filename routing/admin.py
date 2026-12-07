from django.contrib import admin

# Register your models here.

from django.contrib import admin
from .models import FuelStation, FuelPrice


class FuelPriceInline(admin.TabularInline):
    model = FuelPrice
    extra = 0


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = (
        "truckstop_id",
        "name",
        "city",
        "state",
        "latitude",
        "longitude",
    )
    search_fields = ("truckstop_id", "name", "city", "state")
    list_filter = ("state",)
    inlines = [FuelPriceInline]


@admin.register(FuelPrice)
class FuelPriceAdmin(admin.ModelAdmin):
    list_display = ("station", "rack_id", "retail_price", "imported_at")
    list_filter = ("rack_id",)
