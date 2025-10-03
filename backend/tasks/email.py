from __future__ import annotations
from typing import Optional

async def send_email_async(to: str, subject: str, html: str) -> None:
    # TODO: Plug in SMTP or provider. For now, just log.
    print(f"[EMAIL] To: {to} | Subject: {subject}\n{html}")
