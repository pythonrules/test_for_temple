"""Adversarial hardening tests.

Originally written as bug probes; the bugs they exposed are now fixed, so
every test here should pass. Run: python manage.py test core.tests_torture
"""
import json

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from core import views
from core.models import DonationPledge, FacilityRentalRequest, MembershipApplication


def json_post(client, url, payload, **extra):
    return client.post(
        url, data=json.dumps(payload), content_type="application/json", **extra,
    )


class BaseTortureCase(TestCase):
    def setUp(self):
        views._hits.clear()
        self.client = Client()


# ---------------------------------------------------------------------------
# Rentals endpoint
# ---------------------------------------------------------------------------
class RentalEndpointTests(BaseTortureCase):
    URL = "/rentals/"

    def valid_payload(self, **overrides):
        payload = {
            "website": "",
            "salutation": "Mr.",
            "full_name": "Kiran Rao",
            "phone": "757-555-0100",
            "facility_main_hall": True,
            "facility_kitchen_dining": False,
            "facility_dressing_room": False,
            "facility_multipurpose": False,
            "facility_stage": False,
            "event_description": "Ganesh Puja",
            "event_date": "2027-08-15",
            "time_from": "10:00",
            "time_to": "14:00",
            "agreed_to_terms": True,
        }
        payload.update(overrides)
        return payload

    def test_rentals_page_renders(self):
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Reserve a Space")

    def test_valid_rental_creates_record(self):
        response = json_post(self.client, self.URL, self.valid_payload())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertIn("Kiran", response.json()["message"])
        self.assertEqual(FacilityRentalRequest.objects.count(), 1)

    def test_form_encoded_rental_works(self):
        response = self.client.post(self.URL, data={
            "salutation": "Ms.", "full_name": "Devi Nair", "phone": "757-555-0111",
            "facility_stage": "on", "event_description": "Dance recital",
            "event_date": "2027-08-15", "time_from": "10:00", "time_to": "14:00",
            "agreed_to_terms": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FacilityRentalRequest.objects.count(), 1)

    def test_no_facility_selected_rejected(self):
        payload = self.valid_payload(facility_main_hall=False)
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)

    def test_terms_not_agreed_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(agreed_to_terms=False))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)

    def test_end_time_equal_to_start_rejected(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(time_from="10:00", time_to="10:00"),
        )
        self.assertEqual(response.status_code, 400)

    def test_end_time_before_start_rejected(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(time_from="14:00", time_to="10:00"),
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_salutation_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(salutation="Dr."))
        self.assertEqual(response.status_code, 400)

    def test_garbage_date_rejected_not_500(self):
        response = json_post(self.client, self.URL, self.valid_payload(event_date="not-a-date"))
        self.assertEqual(response.status_code, 400)

    def test_impossible_date_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(event_date="2027-02-30"))
        self.assertEqual(response.status_code, 400)

    def test_impossible_time_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(time_from="25:61"))
        self.assertEqual(response.status_code, 400)

    def test_whitespace_name_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name="   "))
        self.assertEqual(response.status_code, 400)

    def test_garbage_phone_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(phone="abc"))
        self.assertEqual(response.status_code, 400)

    def test_single_word_name_greeting_does_not_crash(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name="Madonna"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Madonna", response.json()["message"])

    def test_unicode_name_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name="Šárka Ćirić"))
        self.assertEqual(response.status_code, 200)

    def test_emoji_name_does_not_crash(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name="🕉 Om Prakash"))
        self.assertEqual(response.status_code, 200)

    def test_null_values_rejected_not_500(self):
        payload = {k: None for k in self.valid_payload()}
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 400)

    def test_list_values_do_not_create_garbage_record(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(full_name=["Bobby", "Tables"]),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)

    def test_agreed_to_terms_string_false_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(agreed_to_terms="false"))
        self.assertEqual(response.status_code, 400)

    def test_past_event_date_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(event_date="2020-01-01"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)

    def test_rentals_rate_limited_like_other_forms(self):
        for _ in range(5):
            json_post(self.client, self.URL, self.valid_payload())
        response = json_post(self.client, self.URL, self.valid_payload())
        self.assertEqual(response.status_code, 429)

    def test_rentals_honeypot_blocks_bot(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(website="http://spam.example.com"),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)

    def test_rentals_template_has_honeypot_input(self):
        response = self.client.get(self.URL)
        self.assertContains(response, 'name="website"')

    def test_double_booking_same_slot_rejected(self):
        json_post(self.client, self.URL, self.valid_payload())
        response = json_post(self.client, self.URL, self.valid_payload())
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 1)

    def test_overlapping_booking_rejected(self):
        json_post(self.client, self.URL, self.valid_payload())
        response = json_post(
            self.client, self.URL,
            self.valid_payload(time_from="13:00", time_to="17:00"),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FacilityRentalRequest.objects.count(), 1)

    def test_adjacent_time_slot_allowed(self):
        json_post(self.client, self.URL, self.valid_payload())
        response = json_post(
            self.client, self.URL,
            self.valid_payload(time_from="14:00", time_to="17:00"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FacilityRentalRequest.objects.count(), 2)

    def test_different_facility_same_slot_allowed(self):
        json_post(self.client, self.URL, self.valid_payload())
        response = json_post(
            self.client, self.URL,
            self.valid_payload(facility_main_hall=False, facility_stage=True),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FacilityRentalRequest.objects.count(), 2)


# ---------------------------------------------------------------------------
# Events page
# ---------------------------------------------------------------------------
class EventsPageTests(BaseTortureCase):
    def test_events_page_renders(self):
        response = self.client.get("/events/")
        self.assertEqual(response.status_code, 200)

    @override_settings(
        TEMPLE_CALENDAR_EMBED_SRC="https://calendar.google.com/calendar/embed?src=temple%40example.com"
    )
    def test_calendar_src_comes_from_settings(self):
        response = self.client.get("/events/")
        self.assertContains(response, "temple%40example.com")
        self.assertNotContains(response, "304somu")


# ---------------------------------------------------------------------------
# Donation boundary + hostile values
# ---------------------------------------------------------------------------
class DonationTortureTests(BaseTortureCase):
    URL = "/donate/"

    def valid_payload(self, **overrides):
        payload = {
            "website": "", "full_name": "Ravi Shah", "email": "ravi@example.com",
            "fund": "general", "amount": 25, "is_anonymous": False, "note": "",
        }
        payload.update(overrides)
        return payload

    def test_amount_at_maximum_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=1000000))
        self.assertEqual(response.status_code, 200)

    def test_amount_just_above_maximum_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="1000000.01"))
        self.assertEqual(response.status_code, 400)

    def test_amount_at_minimum_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=1))
        self.assertEqual(response.status_code, 200)

    def test_amount_just_below_minimum_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="0.99"))
        self.assertEqual(response.status_code, 400)

    def test_amount_infinity_rejected_not_500(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="Infinity"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_amount_nan_rejected_not_500(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="NaN"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_amount_scientific_notation_formats_cleanly(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="1e2"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("$100.00", response.json()["message"])
        self.assertNotIn("1E+2", response.json()["message"])

    def test_amount_true_boolean_rejected_not_500(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=True))
        self.assertEqual(response.status_code, 400)

    def test_amount_with_surrounding_spaces_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="  25 "))
        self.assertEqual(response.status_code, 200)

    def test_large_amount_message_has_thousands_separators(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=1000000))
        self.assertIn("$1,000,000.00", response.json()["message"])

    def test_note_exactly_500_chars_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(note="x" * 500))
        self.assertEqual(response.status_code, 200)

    def test_wrong_case_fund_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(fund="General"))
        self.assertEqual(response.status_code, 400)

    def test_is_anonymous_string_true_hides_name(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(is_anonymous="true", full_name="Secret Person"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Secret", response.json()["message"])
        self.assertEqual(DonationPledge.objects.first().full_name, "")

    def test_whitespace_only_name_not_anonymous_rejected(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(full_name="   ", is_anonymous=False),
        )
        self.assertEqual(response.status_code, 400)

    def test_error_message_identifies_the_field(self):
        response = json_post(self.client, self.URL, self.valid_payload(email=""))
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json()["error"].lower())


# ---------------------------------------------------------------------------
# Membership boundary values
# ---------------------------------------------------------------------------
class MembershipTortureTests(BaseTortureCase):
    URL = "/membership/"

    def valid_payload(self, **overrides):
        payload = {
            "website": "", "full_name": "Asha Patel", "email": "a@example.com",
            "phone": "", "tier": "individual", "address": "", "family_members": "",
        }
        payload.update(overrides)
        return payload

    def test_name_at_max_length_accepted(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name="A" * 120))
        self.assertEqual(response.status_code, 200)

    def test_email_at_max_length_accepted(self):
        email = "a" * 188 + "@example.com"  # 200 chars total
        response = json_post(self.client, self.URL, self.valid_payload(email=email))
        self.assertEqual(response.status_code, 200)

    def test_tier_as_list_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(tier=["family"]))
        self.assertEqual(response.status_code, 400)

    def test_wrong_case_tier_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(tier="Family"))
        self.assertEqual(response.status_code, 400)

    def test_garbage_phone_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(phone="abc"))
        self.assertEqual(response.status_code, 400)

    def test_empty_phone_still_optional(self):
        response = json_post(self.client, self.URL, self.valid_payload(phone=""))
        self.assertEqual(response.status_code, 200)

    def test_error_message_identifies_the_field(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name=""))
        self.assertEqual(response.status_code, 400)
        self.assertIn("full name", response.json()["error"].lower())


# ---------------------------------------------------------------------------
# Content-type and body torture
# ---------------------------------------------------------------------------
class ContentTypeTortureTests(BaseTortureCase):
    def _donation(self):
        return {
            "email": "ct@example.com", "fund": "general",
            "amount": 10, "is_anonymous": True,
        }

    def test_json_with_charset_parameter_still_parsed(self):
        response = self.client.post(
            "/donate/", data=json.dumps(self._donation()),
            content_type="application/json; charset=utf-8",
        )
        self.assertEqual(response.status_code, 200)

    def test_uppercase_content_type_still_parsed(self):
        response = self.client.post(
            "/donate/", data=json.dumps(self._donation()),
            content_type="Application/JSON",
        )
        self.assertEqual(response.status_code, 200)

    def test_text_plain_json_body_rejected_cleanly(self):
        response = self.client.post(
            "/donate/", data=json.dumps(self._donation()), content_type="text/plain",
        )
        self.assertEqual(response.status_code, 400)

    def test_empty_body_with_json_content_type(self):
        response = self.client.post("/donate/", data="", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_oversized_body_rejected_not_500(self):
        payload = self._donation()
        payload["note"] = "x" * (3 * 1024 * 1024)  # > DATA_UPLOAD_MAX_MEMORY_SIZE
        client = Client(raise_request_exception=False)
        response = json_post(client, "/donate/", payload)
        self.assertEqual(response.status_code, 400)

    def test_utf16_body_parsed_fine(self):
        # json.loads auto-detects UTF-16, so this legitimately works.
        response = self.client.post(
            "/donate/", data=json.dumps(self._donation()).encode("utf-16"),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(DonationPledge.objects.count(), 1)

    def test_deeply_nested_json_no_crash(self):
        payload = {"a": {"b": {"c": {"d": {"e": 1}}}}, "email": "n@example.com"}
        response = json_post(self.client, "/donate/", payload)
        self.assertEqual(response.status_code, 400)


# ---------------------------------------------------------------------------
# HTTP method / URL torture
# ---------------------------------------------------------------------------
class MethodTortureTests(BaseTortureCase):
    def test_delete_rentals_not_allowed(self):
        response = self.client.delete("/rentals/")
        self.assertEqual(response.status_code, 405)

    def test_options_donate_not_allowed(self):
        response = self.client.options("/donate/")
        self.assertEqual(response.status_code, 405)

    def test_head_requests_allowed_on_form_pages(self):
        for url in ("/donate/", "/membership/", "/rentals/"):
            response = self.client.head(url)
            self.assertEqual(response.status_code, 200, url)

    def test_missing_trailing_slash_redirects(self):
        response = self.client.get("/donate")
        self.assertEqual(response.status_code, 301)


# ---------------------------------------------------------------------------
# Rate limiter behavior
# ---------------------------------------------------------------------------
class RateLimiterTortureTests(BaseTortureCase):
    def _donation(self):
        return {
            "email": "rl@example.com", "fund": "general",
            "amount": 10, "is_anonymous": True,
        }

    def test_limit_recovers_after_window(self):
        for _ in range(6):
            json_post(self.client, "/donate/", self._donation())
        # Simulate the window passing.
        for entry in views._hits.values():
            entry["start"] -= views._WINDOW_SECONDS + 1
        response = json_post(self.client, "/donate/", self._donation())
        self.assertEqual(response.status_code, 200)

    def test_donate_quota_does_not_throttle_membership(self):
        for _ in range(5):
            json_post(self.client, "/donate/", self._donation())
        response = json_post(self.client, "/membership/", {
            "full_name": "New Member", "email": "nm@example.com", "tier": "individual",
        })
        self.assertNotEqual(response.status_code, 429)

    def test_failed_validation_still_counts_toward_limit(self):
        for _ in range(6):
            json_post(self.client, "/donate/", {})
        response = json_post(self.client, "/donate/", self._donation())
        self.assertEqual(response.status_code, 429)

    def test_get_requests_never_throttled(self):
        for _ in range(10):
            self.client.get("/donate/")
        response = self.client.get("/donate/")
        self.assertEqual(response.status_code, 200)

    def test_stale_entries_pruned_when_dict_grows(self):
        now_offset = views._WINDOW_SECONDS + 5
        for i in range(views._MAX_TRACKED_KEYS + 1):
            views._hits[("donate_view", f"10.0.{i // 256}.{i % 256}")] = {
                "start": __import__("time").time() - now_offset, "count": 1,
            }
        json_post(self.client, "/donate/", self._donation())
        self.assertLessEqual(len(views._hits), 2)


# ---------------------------------------------------------------------------
# Admin: submissions are review-only
# ---------------------------------------------------------------------------
class AdminTortureTests(TestCase):
    def setUp(self):
        views._hits.clear()
        self.admin = User.objects.create_superuser("boss", "boss@example.com", "pw12345!")
        self.client = Client(raise_request_exception=False)
        self.client.force_login(self.admin)

    def test_changelists_render(self):
        for slug in ("facilityrentalrequest", "membershipapplication", "donationpledge"):
            response = self.client.get(f"/admin/core/{slug}/")
            self.assertEqual(response.status_code, 200, slug)

    def test_admin_add_is_disabled(self):
        for slug in ("facilityrentalrequest", "membershipapplication", "donationpledge"):
            response = self.client.get(f"/admin/core/{slug}/add/")
            self.assertEqual(response.status_code, 403, slug)
            response = self.client.post(f"/admin/core/{slug}/add/", data={})
            self.assertEqual(response.status_code, 403, slug)
        self.assertEqual(FacilityRentalRequest.objects.count(), 0)
        self.assertEqual(MembershipApplication.objects.count(), 0)
        self.assertEqual(DonationPledge.objects.count(), 0)
