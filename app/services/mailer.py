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


def _layout(lang: str, lines_html: list[str], button: str, link: str, fine_print: str) -> str:
    """The shared email card. Every string passed in is already translated and HTML-escaped."""
    from ..i18n import translate
    return f"""<!doctype html><html lang="{lang}"><body style="margin:0;background:#f6f6f4;font-family:Inter,Arial,'PingFang SC','Microsoft YaHei',sans-serif;color:#0e0f10">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="480" cellpadding="0" cellspacing="0" style="max-width:480px;background:#fff;border:1px solid #e6e6e3;border-radius:16px">
<tr><td style="padding:32px">
<p style="margin:0 0 16px;font-weight:700;font-size:20px">agentry</p>
{"".join(f'<p style="margin:0 0 16px;font-size:16px;line-height:1.5">{x}</p>' for x in lines_html)}
<p style="margin:8px 0 24px"><a href="{_esc(link)}" style="display:inline-block;background:#0e0f10;color:#fff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:10px">{_esc(button)}</a></p>
<p style="margin:0;font-size:13px;color:#55585c;line-height:1.5">{_esc(fine_print)}<br>
{_esc(translate("Button not working? Paste this into your browser:", lang))}<br><span style="word-break:break-all">{_esc(link)}</span></p>
</td></tr></table></td></tr></table></body></html>"""


def verification_email(name: str, link: str, hours: int, lang: str = "en") -> tuple[str, str, str]:
    """(subject, text, html) for the verify-your-email message, in the person's language."""
    from ..i18n import translate, trn
    subject = translate("Confirm your email for Agentry", lang)
    hi = translate("Hi {name},", lang, name=name)
    body = translate("Confirm your email to finish creating your Agentry account.", lang)
    fine = translate("This link works for {time}. If you didn’t sign up, you can ignore this email.", lang,
                     time=trn(hours, "{n} hours", lang))
    text = f"{hi}\n\n{body}\n\n{link}\n\n{fine}\n"
    html = _layout(lang, [_esc(hi), _esc(body)], translate("Confirm my email", lang), link, fine)
    return subject, text, html


def invite_email(inviter: str, workspace: str, role: str, link: str, days: int, lang: str = "en") -> tuple[str, str, str]:
    """(subject, text, html) for a team invite, in the inviter's language."""
    from ..i18n import translate, trn
    role_name = translate(f"role:{role}", lang)
    subject = translate("{inviter} invited you to {workspace} on Agentry", lang, inviter=inviter, workspace=workspace)
    line = "{inviter} invited you to join {workspace} on Agentry as {role}."
    plain = translate(line, lang, inviter=inviter, workspace=workspace, role=role_name)
    rich = translate(line, lang, inviter=f"<b>{_esc(inviter)}</b>", workspace=f"<b>{_esc(workspace)}</b>",
                     role=_esc(role_name))
    fine = translate("This link works for {time} and only for this email address. If you weren’t expecting it, "
                     "you can ignore this email.", lang, time=trn(days, "{n} days", lang))
    accept = translate("Accept the invite and create your account:", lang)
    text = f"{translate('Hi,', lang)}\n\n{plain}\n\n{accept}\n\n{link}\n\n{fine}\n"
    html = _layout(lang, [rich], translate("Accept the invite", lang), link, fine)
    return subject, text, html


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
