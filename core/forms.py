import re

from django import forms
from django.db.models import Q
from django.utils import timezone

from .models import DonationPledge, FacilityRentalRequest, MembershipApplication


def _validate_phone(value):
    digits = re.sub(r"\D", "", value)
    if not 7 <= len(digits) <= 15:
        raise forms.ValidationError("Please enter a valid phone number.")
    return value.strip()


class HoneypotMixin(forms.Form):
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_website(self):
        value = self.cleaned_data.get("website")
        if value:
            raise forms.ValidationError("Submission rejected.")
        return value


class RentalForm(HoneypotMixin):
    SALUTATION_CHOICES = [
        ("Mr.", "Mr."),
        ("Mrs.", "Mrs."),
        ("Ms.", "Ms."),
    ]

    FACILITY_FIELDS = [
        "facility_main_hall", "facility_kitchen_dining",
        "facility_dressing_room", "facility_multipurpose", "facility_stage",
    ]

    salutation = forms.ChoiceField(choices=SALUTATION_CHOICES, label="Title")
    full_name = forms.CharField(max_length=120, label="Full Name")
    phone = forms.CharField(max_length=30, label="Phone Number")

    facility_main_hall = forms.BooleanField(required=False)
    facility_kitchen_dining = forms.BooleanField(required=False)
    facility_dressing_room = forms.BooleanField(required=False)
    facility_multipurpose = forms.BooleanField(required=False)
    facility_stage = forms.BooleanField(required=False)

    event_description = forms.CharField(max_length=300, label="Event Description")
    event_date = forms.DateField(label="Event Date")
    time_from = forms.TimeField(label="Start Time")
    time_to = forms.TimeField(label="End Time")
    agreed_to_terms = forms.BooleanField(label="Terms Agreement")

    def clean_full_name(self):
        name = (self.cleaned_data.get("full_name") or "").strip()
        if not name:
            raise forms.ValidationError("Please enter your full name.")
        return name

    def clean_phone(self):
        return _validate_phone(self.cleaned_data.get("phone") or "")

    def clean_event_date(self):
        event_date = self.cleaned_data["event_date"]
        if event_date < timezone.localdate():
            raise forms.ValidationError("The event date cannot be in the past.")
        return event_date

    def clean(self):
        cleaned_data = super().clean()
        requested = [f for f in self.FACILITY_FIELDS if cleaned_data.get(f)]
        if not requested:
            raise forms.ValidationError("Please select at least one facility.")
        time_from = cleaned_data.get("time_from")
        time_to = cleaned_data.get("time_to")
        if time_from and time_to and time_to <= time_from:
            self.add_error("time_to", "End time must be after start time.")
            return cleaned_data

        event_date = cleaned_data.get("event_date")
        if event_date and time_from and time_to:
            facility_q = Q()
            for f in requested:
                facility_q |= Q(**{f: True})
            clash = FacilityRentalRequest.objects.filter(
                facility_q,
                event_date=event_date,
                time_from__lt=time_to,
                time_to__gt=time_from,
            ).exists()
            if clash:
                raise forms.ValidationError(
                    "One or more of the selected facilities is already requested for that "
                    "date and time. Please choose a different time, or call the temple "
                    "office at 757-382-7776."
                )
        return cleaned_data


class MembershipForm(HoneypotMixin):
    full_name = forms.CharField(max_length=120, label="Full Name")
    email = forms.EmailField(max_length=200, label="Email Address")
    phone = forms.CharField(max_length=30, required=False, label="Phone")
    tier = forms.ChoiceField(choices=MembershipApplication.TIER_CHOICES, label="Membership Tier")
    address = forms.CharField(max_length=200, required=False, label="Mailing Address")
    family_members = forms.CharField(max_length=200, required=False, label="Family Members")

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        if not phone:
            return ""
        return _validate_phone(phone)


class DonationForm(HoneypotMixin):
    full_name = forms.CharField(max_length=120, required=False, label="Full Name")
    is_anonymous = forms.BooleanField(required=False, label="Give anonymously")
    email = forms.EmailField(max_length=200, label="Email Address")
    fund = forms.ChoiceField(choices=DonationPledge.FUND_CHOICES, label="Designate Your Gift")
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=1, max_value=1000000, label="Amount")
    note = forms.CharField(max_length=500, required=False, widget=forms.Textarea, label="Note")

    def clean(self):
        cleaned_data = super().clean()
        is_anonymous = cleaned_data.get("is_anonymous")
        full_name = cleaned_data.get("full_name")
        if not is_anonymous and not full_name:
            self.add_error("full_name", "Please enter your name, or choose to give anonymously.")
        return cleaned_data
