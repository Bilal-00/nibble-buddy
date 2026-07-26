"""
Custom SMTP backend that skips SSL hostname verification.
Use when the mail server's certificate doesn't match the hostname (e.g. shared hosting).
"""
import ssl

from django.core.mail.backends.smtp import EmailBackend as SMTPEmailBackend


class EmailBackend(SMTPEmailBackend):
    """SMTP backend that does not verify certificate hostname (for hostname mismatch)."""

    @property
    def ssl_context(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
