"""Outgoing email over the SMTP server the platform admin set (Admin › Email)."""
from __future__ import annotations

import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from flask import current_app

from . import platform


class MailError(Exception):
    """The message could not be sent (not configured, refused, or unreachable)."""


def send(to: str, subject: str, text: str, html: str | None = None, settings: dict | None = None) -> None:
    cfg = settings or platform.get("email")
    if not (cfg["host"] and cfg["from_email"]):
        raise MailError("Email isn't set up yet (Admin › Email).")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((cfg["from_name"] or "Agentry", cfg["from_email"]))
    msg["To"] = to
    msg["Message-ID"] = make_msgid(domain=cfg["from_email"].split("@")[-1])
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    port, security = int(cfg["port"] or 587), (cfg["security"] or "starttls").lower()
    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(cfg["host"], port, timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(cfg["host"], port, timeout=20)
        with server:
            server.ehlo()
            if security == "starttls":
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if cfg["username"]:
                server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
    except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
        current_app.logger.warning("email to %s via %s:%s failed: %s", to, cfg["host"], port, exc)
        raise MailError(_friendly(exc, cfg["host"])) from exc


def _friendly(exc: Exception, host: str = "") -> str:
    if isinstance(exc, socket.gaierror):
        return (f"Couldn't find the SMTP server \"{host}\". Check the spelling (for Hostinger it's smtp.hostinger.com). "
                "If it's right, the server's DNS isn't working.")
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "The SMTP server refused the username or password."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "The SMTP server refused that recipient address."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "The SMTP server refused the From address. Use an address your mail provider allows."
    if isinstance(exc, (TimeoutError, ConnectionRefusedError)) or "timed out" in str(exc).lower():
        return "Couldn't connect to the SMTP server. Check the host, port and security setting."
    if isinstance(exc, ssl.SSLError):
        return "Secure connection failed. Try the other security setting (STARTTLS on 587, SSL on 465)."
    return f"Sending failed: {exc.__class__.__name__}: {str(exc)[:160]}"


def verification_email(name: str, link: str, hours: int) -> tuple[str, str, str]:
    """(subject, text, html) for the verify-your-email message."""
    subject = "Confirm your email for Agentry"
    text = (f"Hi {name},\n\nConfirm your email to finish creating your Agentry account:\n\n{link}\n\n"
            f"This link works for {hours} hours. If you didn't sign up, ignore this email.\n")
    html = f"""<!doctype html><html><body style="margin:0;background:#f6f6f4;font-family:Inter,Arial,sans-serif;color:#0e0f10">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="480" cellpadding="0" cellspacing="0" style="max-width:480px;background:#fff;border:1px solid #e6e6e3;border-radius:16px">
<tr><td style="padding:32px">
<p style="margin:0 0 16px;font-weight:700;font-size:20px">agentry</p>
<p style="margin:0 0 12px;font-size:16px">Hi {_esc(name)},</p>
<p style="margin:0 0 24px;font-size:16px;line-height:1.5">Confirm your email to finish creating your account.</p>
<p style="margin:0 0 24px"><a href="{_esc(link)}" style="display:inline-block;background:#0e0f10;color:#fff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:10px">Confirm my email</a></p>
<p style="margin:0;font-size:13px;color:#55585c;line-height:1.5">This link works for {hours} hours. If you didn't sign up, you can ignore this email.<br>
Button not working? Paste this into your browser:<br><span style="word-break:break-all">{_esc(link)}</span></p>
</td></tr></table></td></tr></table></body></html>"""
    return subject, text, html


def invite_email(inviter: str, workspace: str, role: str, link: str, days: int) -> tuple[str, str, str]:
    """(subject, text, html) for a team invite."""
    subject = f"{inviter} invited you to {workspace} on Agentry"
    text = (f"Hi,\n\n{inviter} invited you to join {workspace} on Agentry as {role}.\n\n"
            f"Accept the invite and create your account:\n\n{link}\n\n"
            f"This link works for {days} days and only for this email address. If you weren't expecting it, ignore this email.\n")
    html = f"""<!doctype html><html><body style="margin:0;background:#f6f6f4;font-family:Inter,Arial,sans-serif;color:#0e0f10">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="480" cellpadding="0" cellspacing="0" style="max-width:480px;background:#fff;border:1px solid #e6e6e3;border-radius:16px">
<tr><td style="padding:32px">
<p style="margin:0 0 16px;font-weight:700;font-size:20px">agentry</p>
<p style="margin:0 0 24px;font-size:16px;line-height:1.5"><b>{_esc(inviter)}</b> invited you to join <b>{_esc(workspace)}</b> as {_esc(role)}.</p>
<p style="margin:0 0 24px"><a href="{_esc(link)}" style="display:inline-block;background:#0e0f10;color:#fff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:10px">Accept the invite</a></p>
<p style="margin:0;font-size:13px;color:#55585c;line-height:1.5">This link works for {days} days and only for this email address. If you weren't expecting it, you can ignore this email.<br>
Button not working? Paste this into your browser:<br><span style="word-break:break-all">{_esc(link)}</span></p>
</td></tr></table></td></tr></table></body></html>"""
    return subject, text, html


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
