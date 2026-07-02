import json
import time
from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from .forms import DonationForm, MembershipForm, RentalForm
from .models import DonationPledge, FacilityRentalRequest, MembershipApplication

_hits = {}
_WINDOW_SECONDS = 60
_MAX_PER_WINDOW = 5
_MAX_TRACKED_KEYS = 1000

# NOTE: this limiter keys on REMOTE_ADDR and keeps state in process memory.
# Behind a reverse proxy every visitor shares the proxy's address, and each
# worker process keeps its own counts — swap in a cache-backed limiter keyed
# on the real client IP before deploying behind a proxy or multiple workers.


def rate_limited(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.method == "POST":
            now = time.time()
            if len(_hits) > _MAX_TRACKED_KEYS:
                for stale in [k for k, v in _hits.items() if now - v["start"] > _WINDOW_SECONDS]:
                    del _hits[stale]
            # Per-view buckets so e.g. donating doesn't eat the membership quota.
            key = (view_func.__name__, request.META.get("REMOTE_ADDR", "unknown"))
            entry = _hits.get(key)
            if not entry or now - entry["start"] > _WINDOW_SECONDS:
                _hits[key] = {"start": now, "count": 1}
            else:
                entry["count"] += 1
                if entry["count"] > _MAX_PER_WINDOW:
                    return JsonResponse(
                        {"ok": False, "error": "Too many requests. Please try again in a minute."},
                        status=429,
                    )
        return view_func(request, *args, **kwargs)

    return wrapper


def _parse_body(request):
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}
        # Drop nested structures so a list/object never gets str()-coerced
        # into a stored value like "['Bobby', 'Tables']".
        return {
            k: v for k, v in data.items()
            if v is None or isinstance(v, (str, int, float, bool))
        }
    return request.POST


def _errors_to_message(form):
    parts = []
    for name, field_errors in form.errors.items():
        if name == "__all__":
            parts.extend(field_errors)
        else:
            field = form.fields.get(name)
            label = (field.label if field and field.label else name.replace("_", " ").title())
            parts.extend(f"{label}: {err}" for err in field_errors)
    return " ".join(parts) or "Please check your submission."


def home(request):
    return render(request, "core/home.html")


def events_view(request):
    return render(request, "core/events.html", {
        "calendar_src": settings.TEMPLE_CALENDAR_EMBED_SRC,
    })


@require_http_methods(["GET", "HEAD", "POST"])
@rate_limited
def rental_view(request):
    if request.method == "POST":
        form = RentalForm(_parse_body(request))
        if form.is_valid():
            cd = form.cleaned_data
            rental = FacilityRentalRequest.objects.create(
                salutation=cd["salutation"],
                full_name=cd["full_name"],
                phone=cd["phone"],
                facility_main_hall=cd.get("facility_main_hall", False),
                facility_kitchen_dining=cd.get("facility_kitchen_dining", False),
                facility_dressing_room=cd.get("facility_dressing_room", False),
                facility_multipurpose=cd.get("facility_multipurpose", False),
                facility_stage=cd.get("facility_stage", False),
                event_description=cd["event_description"],
                event_date=cd["event_date"],
                time_from=cd["time_from"],
                time_to=cd["time_to"],
                agreed_to_terms=cd["agreed_to_terms"],
            )
            first_name = rental.full_name.split()[0]
            return JsonResponse({
                "ok": True,
                "message": (
                    f"Thank you, {first_name}! Your facility request has been submitted. "
                    f"The temple committee will contact you to confirm availability."
                ),
            })
        return JsonResponse({"ok": False, "error": _errors_to_message(form)}, status=400)
    return render(request, "core/rentals.html")


@require_http_methods(["GET", "HEAD", "POST"])
@rate_limited
def membership_view(request):
    if request.method == "POST":
        form = MembershipForm(_parse_body(request))
        if form.is_valid():
            application = MembershipApplication.objects.create(
                full_name=form.cleaned_data["full_name"],
                email=form.cleaned_data["email"],
                phone=form.cleaned_data.get("phone", ""),
                tier=form.cleaned_data["tier"],
                address=form.cleaned_data.get("address", ""),
                family_members=form.cleaned_data.get("family_members", ""),
            )
            first_name = application.full_name.split()[0]
            tier_label = application.get_tier_display()
            return JsonResponse({
                "ok": True,
                "message": (
                    f"Thank you, {first_name}! Your {tier_label} membership application has been "
                    f"received. We'll be in touch by email at {application.email}."
                ),
            })
        return JsonResponse({"ok": False, "error": _errors_to_message(form)}, status=400)

    return render(request, "core/membership.html")


@require_http_methods(["GET", "HEAD", "POST"])
@rate_limited
def donate_view(request):
    if request.method == "POST":
        form = DonationForm(_parse_body(request))
        if form.is_valid():
            is_anonymous = form.cleaned_data["is_anonymous"]
            pledge = DonationPledge.objects.create(
                full_name="" if is_anonymous else form.cleaned_data["full_name"],
                is_anonymous=is_anonymous,
                email=form.cleaned_data["email"],
                fund=form.cleaned_data["fund"],
                amount=form.cleaned_data["amount"],
                note=form.cleaned_data.get("note", ""),
            )
            greeting = "" if pledge.is_anonymous else f", {pledge.full_name.split()[0]}"
            return JsonResponse({
                "ok": True,
                "message": (
                    f"Thank you{greeting}! Your pledge of ${pledge.amount:,.2f} has been recorded. "
                    f"Our team will follow up at {pledge.email} with payment details."
                ),
            })
        return JsonResponse({"ok": False, "error": _errors_to_message(form)}, status=400)

    return render(request, "core/donate.html")
