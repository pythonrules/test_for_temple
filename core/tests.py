import json

from django.test import Client, TestCase
from django.urls import reverse

from core import views
from core.models import DonationPledge, MembershipApplication


def json_post(client, url, payload, **extra):
    return client.post(
        url,
        data=json.dumps(payload),
        content_type="application/json",
        **extra,
    )


class BaseTestCase(TestCase):
    def setUp(self):
        # The rate limiter keeps per-IP state in a module-level dict that
        # persists across requests in the same process. Clear it so each test
        # starts from a clean slate and isn't poisoned by previous tests.
        views._hits.clear()
        self.client = Client()


# ---------------------------------------------------------------------------
# Page rendering
# ---------------------------------------------------------------------------
class PageRenderingTests(BaseTestCase):
    def test_home_page_renders(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertContains(response, "Hindu Temple")

    def test_membership_page_renders(self):
        response = self.client.get(reverse("membership"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/membership.html")
        self.assertContains(response, "Become a Member")

    def test_donate_page_renders(self):
        response = self.client.get(reverse("donate"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/donate.html")
        self.assertContains(response, "Make a Donation")

    def test_unknown_page_404(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)

    def test_home_links_all_backend_routes(self):
        """Membership, donate, events, and rentals are all real routes."""
        response = self.client.get(reverse("home"))
        content = response.content.decode()
        self.assertIn('href="/membership/"', content)
        self.assertIn('href="/donate/"', content)
        self.assertIn('href="/events/"', content)
        self.assertIn('href="/rentals/"', content)


# ---------------------------------------------------------------------------
# Membership form
# ---------------------------------------------------------------------------
class MembershipTests(BaseTestCase):
    URL = "/membership/"

    def valid_payload(self, **overrides):
        payload = {
            "website": "",
            "full_name": "Asha Patel",
            "email": "asha@example.com",
            "phone": "757-555-0199",
            "tier": "family",
            "address": "123 Main St",
            "family_members": "Asha, Raj",
        }
        payload.update(overrides)
        return payload

    def test_valid_membership_creates_record(self):
        response = json_post(self.client, self.URL, self.valid_payload())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertIn("Asha", data["message"])
        self.assertEqual(MembershipApplication.objects.count(), 1)
        member = MembershipApplication.objects.first()
        self.assertEqual(member.email, "asha@example.com")
        self.assertEqual(member.tier, "family")

    def test_membership_form_encoded_also_works(self):
        response = self.client.post(self.URL, data=self.valid_payload())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(MembershipApplication.objects.count(), 1)

    def test_optional_fields_can_be_omitted(self):
        payload = {
            "full_name": "Solo Member",
            "email": "solo@example.com",
            "tier": "individual",
        }
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        member = MembershipApplication.objects.get(email="solo@example.com")
        self.assertEqual(member.phone, "")
        self.assertEqual(member.address, "")

    def test_missing_full_name_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(full_name=""))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_invalid_email_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(email="not-an-email"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_missing_tier_rejected(self):
        payload = self.valid_payload()
        del payload["tier"]
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_invalid_tier_choice_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(tier="platinum"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_honeypot_blocks_bot(self):
        response = json_post(self.client, self.URL, self.valid_payload(website="http://spam.com"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_get_does_not_create_record(self):
        self.client.get(self.URL)
        self.assertEqual(MembershipApplication.objects.count(), 0)


# ---------------------------------------------------------------------------
# Donation form
# ---------------------------------------------------------------------------
class DonationTests(BaseTestCase):
    URL = "/donate/"

    def valid_payload(self, **overrides):
        payload = {
            "website": "",
            "full_name": "Ravi Shah",
            "email": "ravi@example.com",
            "fund": "renovation",
            "amount": 251,
            "is_anonymous": False,
            "note": "In honor of my parents",
        }
        payload.update(overrides)
        return payload

    def test_valid_donation_creates_record(self):
        response = json_post(self.client, self.URL, self.valid_payload())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertIn("Ravi", data["message"])
        self.assertEqual(DonationPledge.objects.count(), 1)
        pledge = DonationPledge.objects.first()
        self.assertEqual(str(pledge.amount), "251.00")
        self.assertEqual(pledge.fund, "renovation")

    def test_anonymous_donation_without_name_succeeds(self):
        payload = {
            "email": "anon@example.com",
            "fund": "general",
            "amount": 51,
            "is_anonymous": True,
        }
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        pledge = DonationPledge.objects.get(email="anon@example.com")
        self.assertTrue(pledge.is_anonymous)
        self.assertEqual(pledge.full_name, "")

    def test_anonymous_discards_provided_name(self):
        response = json_post(
            self.client, self.URL,
            self.valid_payload(is_anonymous=True, full_name="Should Be Hidden"),
        )
        self.assertEqual(response.status_code, 200)
        pledge = DonationPledge.objects.first()
        self.assertEqual(pledge.full_name, "")
        # message should not leak the name
        self.assertNotIn("Should", response.json()["message"])

    def test_named_donation_requires_name(self):
        payload = {
            "email": "noname@example.com",
            "fund": "general",
            "amount": 51,
            "is_anonymous": False,
        }
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.json()["error"].lower())
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_invalid_fund_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(fund="crypto"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_amount_below_minimum_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=0))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_negative_amount_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=-50))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_amount_above_maximum_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount=2000000))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_non_numeric_amount_rejected(self):
        response = json_post(self.client, self.URL, self.valid_payload(amount="lots"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_honeypot_blocks_bot(self):
        response = json_post(self.client, self.URL, self.valid_payload(website="http://spam.com"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_note_is_optional(self):
        payload = self.valid_payload()
        del payload["note"]
        response = json_post(self.client, self.URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])


# ---------------------------------------------------------------------------
# Security: CSRF + rate limiting
# ---------------------------------------------------------------------------
class SecurityTests(BaseTestCase):
    def test_post_without_csrf_token_is_forbidden(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            "/donate/",
            data=json.dumps({
                "email": "x@example.com",
                "fund": "general",
                "amount": 51,
                "is_anonymous": True,
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_rate_limit_blocks_after_threshold(self):
        payload = {
            "email": "spammer@example.com",
            "fund": "general",
            "amount": 10,
            "is_anonymous": True,
        }
        # First 5 should pass the rate limiter.
        for _ in range(5):
            response = json_post(self.client, "/donate/", payload)
            self.assertNotEqual(response.status_code, 429)
        # 6th within the window should be throttled.
        response = json_post(self.client, "/donate/", payload)
        self.assertEqual(response.status_code, 429)
        self.assertFalse(response.json()["ok"])

    def test_rate_limit_is_per_ip(self):
        payload = {
            "email": "user@example.com",
            "fund": "general",
            "amount": 10,
            "is_anonymous": True,
        }
        for _ in range(6):
            json_post(self.client, "/donate/", payload, REMOTE_ADDR="10.0.0.1")
        # A different IP should not be throttled by the first IP's activity.
        response = json_post(self.client, "/donate/", payload, REMOTE_ADDR="10.0.0.2")
        self.assertNotEqual(response.status_code, 429)


# ---------------------------------------------------------------------------
# Robustness / hostile input
# ---------------------------------------------------------------------------
class RobustnessTests(BaseTestCase):
    def test_malformed_json_returns_400_not_500(self):
        response = self.client.post(
            "/donate/", data="{not valid json", content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_json_array_body_returns_400_not_500(self):
        response = self.client.post(
            "/donate/", data="[1, 2, 3]", content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_json_string_body_returns_400_not_500(self):
        response = self.client.post(
            "/membership/", data='"just a string"', content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_json_number_body_returns_400_not_500(self):
        response = self.client.post(
            "/donate/", data="42", content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_empty_json_object_returns_400(self):
        response = json_post(self.client, "/membership/", {})
        self.assertEqual(response.status_code, 400)

    def test_whitespace_only_name_rejected(self):
        response = json_post(self.client, "/membership/", {
            "full_name": "   ", "email": "ws@example.com", "tier": "individual",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_overlong_name_rejected(self):
        response = json_post(self.client, "/membership/", {
            "full_name": "A" * 121, "email": "long@example.com", "tier": "individual",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MembershipApplication.objects.count(), 0)

    def test_overlong_note_rejected(self):
        response = json_post(self.client, "/donate/", {
            "email": "note@example.com", "fund": "general", "amount": 25,
            "is_anonymous": True, "note": "x" * 501,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_two_decimal_place_amount_accepted(self):
        response = json_post(self.client, "/donate/", {
            "email": "cents@example.com", "fund": "general", "amount": "50.50",
            "is_anonymous": True,
        })
        self.assertEqual(response.status_code, 200)
        pledge = DonationPledge.objects.get(email="cents@example.com")
        self.assertEqual(str(pledge.amount), "50.50")

    def test_too_many_decimal_places_rejected(self):
        response = json_post(self.client, "/donate/", {
            "email": "frac@example.com", "fund": "general", "amount": "50.555",
            "is_anonymous": True,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DonationPledge.objects.count(), 0)

    def test_put_method_not_allowed(self):
        response = self.client.put("/donate/", data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 405)

    def test_donate_get_does_not_create_record(self):
        self.client.get("/donate/")
        self.assertEqual(DonationPledge.objects.count(), 0)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class ModelTests(TestCase):
    def test_membership_str(self):
        member = MembershipApplication.objects.create(
            full_name="Jane Doe", email="jane@example.com", tier="lifetime",
        )
        self.assertEqual(str(member), "Jane Doe (Lifetime)")

    def test_donation_str_named(self):
        pledge = DonationPledge.objects.create(
            full_name="John Roe", email="john@example.com", fund="general", amount=100,
        )
        self.assertIn("John Roe", str(pledge))
        self.assertIn("100", str(pledge))

    def test_donation_str_anonymous(self):
        pledge = DonationPledge.objects.create(
            full_name="", is_anonymous=True, email="a@example.com", fund="general", amount=100,
        )
        self.assertIn("Anonymous", str(pledge))

    def test_membership_ordering_newest_first(self):
        first = MembershipApplication.objects.create(
            full_name="First", email="first@example.com", tier="individual",
        )
        second = MembershipApplication.objects.create(
            full_name="Second", email="second@example.com", tier="individual",
        )
        ordered = list(MembershipApplication.objects.all())
        self.assertEqual(ordered[0], second)
        self.assertEqual(ordered[1], first)

