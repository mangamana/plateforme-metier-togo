from django.contrib import admin

from .models import Listing, Reservation


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "price", "status", "owner", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("title",)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("listing", "renter", "start_date", "end_date", "status")
    list_filter = ("status",)
