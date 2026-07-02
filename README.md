# Hindu Temple of Hampton Roads — Website

Modern redesign built with Django. **Membership**, **Donate**, and **Facility Rentals** are wired to a real backend; the **Events** page shows an embedded Google Calendar. Every other nav item is informational only (in-page anchors or "details coming soon" cards).

## Run it

```
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Visit http://127.0.0.1:8000

## View submissions

Membership applications, donation pledges, and facility rental requests are saved to the database (`db.sqlite3`). To browse them in the admin panel:

```
python manage.py createsuperuser
python manage.py runserver
```

Then go to http://127.0.0.1:8000/admin/

Submissions in the admin are **review-only**: every field is read-only and the "Add" button is disabled, since records should only ever come in through the public forms. Deleting spam entries is still allowed.

## Events calendar

The **Events** page (`/events/`) embeds a Google Calendar. The embed URL lives in `templehr/settings.py` as `TEMPLE_CALENDAR_EMBED_SRC`.

> **Before going live:** the embed currently points at a placeholder personal calendar. Create a Google account owned by the temple, make its calendar public (Google Calendar → Settings → Access permissions → "Make available to public"), then paste the new embed URL into `TEMPLE_CALENDAR_EMBED_SRC`. Whoever manages that Google account can add/edit events from any device — no code changes needed.

## Spam & abuse protection

All three forms share the same defenses:

- **Honeypot field** — a hidden `website` input; any submission that fills it is rejected.
- **Per-IP, per-form rate limiting** — max 5 POSTs per minute per form. Note: the limiter keeps state in process memory and keys on `REMOTE_ADDR`, which is fine for the dev server but should be swapped for a cache-backed limiter (keyed on the real client IP) before deploying behind a reverse proxy or multiple workers.
- **CSRF protection** via Django's middleware.

Rental requests additionally reject past event dates and time slots that overlap an existing request for the same facility.

## Project layout

- `core/` — Django app: models (`FacilityRentalRequest`, `MembershipApplication`, `DonationPledge`), forms, views, templates
- `static/css/style.css` — design system (colors, layout, components)
- `static/js/` — nav/scroll behavior (`main.js`) and shared form submission (`forms.js`)
- `templehr/` — Django project settings/urls

## Notes

- Donations are recorded as **pledges** (name, email, amount, fund, note) — no real payment processor is wired up. Wire in Stripe/PayPal later if you want to actually collect money.
- Run the test suite with `python manage.py test` (113 tests: `core/tests.py` covers pages and the membership/donation forms; `core/tests_torture.py` is an adversarial hardening suite covering rentals, hostile input, rate limiting, and admin behavior).
- Before deploying: set `DEBUG = False`, generate a fresh `SECRET_KEY`, update `ALLOWED_HOSTS`, and serve over HTTPS (`python manage.py check --deploy` lists the details).
