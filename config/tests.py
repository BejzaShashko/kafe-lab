"""Foundation checks that never open a database connection."""

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse


class FoundationTests(SimpleTestCase):
    def test_postgresql_backend(self):
        self.assertEqual(
            settings.DATABASES["default"]["ENGINE"], "django.db.backends.postgresql"
        )

    def test_anonymous_admin_login_renders_in_macedonian(self):
        response = self.client.get(reverse("admin:login"))
        self.assertContains(response, 'lang="mk"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
