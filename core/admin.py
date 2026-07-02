from django.contrib import admin

from .models import DonationPledge, FacilityRentalRequest, MembershipApplication


class ReadOnlySubmissionAdmin(admin.ModelAdmin):
    """Submissions arrive via the public forms; the admin is for review only.

    Every field is readonly, so an Add form would try to save NULLs/blanks —
    disable adding entirely instead of letting Save crash or create empty rows.
    """

    def has_add_permission(self, request):
        return False


@admin.register(FacilityRentalRequest)
class FacilityRentalRequestAdmin(ReadOnlySubmissionAdmin):
    list_display = ("full_name", "salutation", "event_description", "facilities_display", "event_date", "time_from", "time_to", "submitted_at")
    list_filter = ("event_date", "facility_main_hall", "facility_kitchen_dining", "facility_multipurpose", "facility_stage", "facility_dressing_room")
    search_fields = ("full_name", "phone", "event_description")
    readonly_fields = [f.name for f in FacilityRentalRequest._meta.fields]
    date_hierarchy = "event_date"


@admin.register(MembershipApplication)
class MembershipApplicationAdmin(ReadOnlySubmissionAdmin):
    list_display = ("full_name", "email", "tier", "phone", "submitted_at")
    list_filter = ("tier",)
    search_fields = ("full_name", "email")
    readonly_fields = [f.name for f in MembershipApplication._meta.fields]


@admin.register(DonationPledge)
class DonationPledgeAdmin(ReadOnlySubmissionAdmin):
    list_display = ("full_name", "is_anonymous", "email", "fund", "amount", "submitted_at")
    list_filter = ("fund", "is_anonymous")
    search_fields = ("full_name", "email")
    readonly_fields = [f.name for f in DonationPledge._meta.fields]
