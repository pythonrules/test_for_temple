from django.db import models


class FacilityRentalRequest(models.Model):
    SALUTATION_CHOICES = [
        ("Mr.", "Mr."),
        ("Mrs.", "Mrs."),
        ("Ms.", "Ms."),
    ]

    salutation = models.CharField(max_length=5, choices=SALUTATION_CHOICES)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)

    facility_main_hall = models.BooleanField(default=False)
    facility_kitchen_dining = models.BooleanField(default=False)
    facility_dressing_room = models.BooleanField(default=False)
    facility_multipurpose = models.BooleanField(default=False)
    facility_stage = models.BooleanField(default=False)

    event_description = models.CharField(max_length=300)
    event_date = models.DateField()
    time_from = models.TimeField()
    time_to = models.TimeField()

    agreed_to_terms = models.BooleanField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.salutation} {self.full_name} — {self.event_description} on {self.event_date}"

    def facilities_display(self):
        items = [
            (self.facility_main_hall, "Main Hall"),
            (self.facility_kitchen_dining, "Kitchen/Dining Hall"),
            (self.facility_dressing_room, "Dressing Room"),
            (self.facility_multipurpose, "Multipurpose Room"),
            (self.facility_stage, "Stage"),
        ]
        return ", ".join(label for checked, label in items if checked)

    facilities_display.short_description = "Facilities"


class MembershipApplication(models.Model):
    TIER_CHOICES = [
        ("individual", "Individual"),
        ("family", "Family"),
        ("senior", "Senior"),
        ("lifetime", "Lifetime"),
    ]

    full_name = models.CharField(max_length=120)
    email = models.EmailField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    tier = models.CharField(max_length=20, choices=TIER_CHOICES)
    address = models.CharField(max_length=200, blank=True)
    family_members = models.CharField(max_length=200, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.full_name} ({self.get_tier_display()})"


class DonationPledge(models.Model):
    FUND_CHOICES = [
        ("general", "General Fund"),
        ("renovation", "Renovation Fund"),
        ("ihf-endowment", "IHF Endowment"),
        ("bhajan-prasad", "Bhajan Prasad Sponsorship"),
    ]

    full_name = models.CharField(max_length=120, blank=True)
    is_anonymous = models.BooleanField(default=False)
    email = models.EmailField(max_length=200)
    fund = models.CharField(max_length=20, choices=FUND_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.TextField(max_length=500, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        donor = "Anonymous" if self.is_anonymous else self.full_name
        return f"{donor} - ${self.amount} ({self.get_fund_display()})"
