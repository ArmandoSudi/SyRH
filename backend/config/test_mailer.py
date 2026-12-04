"""The mail settings from EMAIL_URL (notifications D13)."""

from django.test import SimpleTestCase

from config.settings import mailer


class MailerTests(SimpleTestCase):
    def test_console_without_a_server(self):
        self.assertEqual(
            mailer("consolemail://"),
            {"BACKEND": "django.core.mail.backends.console.EmailBackend"},
        )

    def test_smtp_with_starttls(self):
        entry = mailer("smtp+tls://syrh%40arptc.example:se%40cret@smtp.arptc.example:587")
        self.assertEqual(entry["BACKEND"], "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(entry["OPTIONS"], {
            "host": "smtp.arptc.example", "port": 587, "username": "syrh@arptc.example",
            "password": "se@cret", "use_tls": True, "use_ssl": False, "timeout": 30,
        })  # fmt: skip

    def test_smtp_over_ssl(self):
        options = mailer("smtp+ssl://u:p@smtp.arptc.example:465")["OPTIONS"]
        self.assertEqual(
            (options["port"], options["use_tls"], options["use_ssl"]), (465, False, True)
        )
