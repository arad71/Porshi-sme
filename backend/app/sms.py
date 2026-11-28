"""SMS sending. Swap providers with SMS_PROVIDER; keep gateway-specific code inside HttpGateway.send."""
import logging
from decimal import Decimal

import httpx

from .config import settings

log = logging.getLogger("sms")
BN_DIGITS = "০১২৩৪৫৬৭৮৯"


def bn_amount(v: Decimal) -> str:
    n = f"{v:,.0f}" if v == v.to_integral_value() else f"{v:,.2f}"
    return "".join(BN_DIGITS[int(ch)] if ch.isdigit() else ch for ch in n)


def reminder_text(customer_name: str, shop_name: str, shop_phone: str, due: Decimal) -> str:
    return (f"প্রিয় {customer_name}, {shop_name}-এ আপনার বাকি ৳{bn_amount(due)}। "
            f"অনুগ্রহ করে পরিশোধ করুন। যোগাযোগ: {shop_phone}। ধন্যবাদ।")


def to_intl(phone: str) -> str:
    """01XXXXXXXXX -> 8801XXXXXXXXX (format most BD gateways expect)."""
    p = "".join(ch for ch in phone if ch.isdigit())
    if p.startswith("01"):
        p = "88" + p
    return p


def valid_bd_mobile(phone: str | None) -> bool:
    p = to_intl(phone or "")
    return len(p) == 13 and p.startswith("8801") and p[4] in "3456789"


class SendResult:
    def __init__(self, ok: bool, response: str):
        self.ok, self.response = ok, response[:500]


class ConsoleGateway:
    def send(self, phone: str, message: str) -> SendResult:
        log.warning("SMS (console) to %s: %s", phone, message)
        return SendResult(True, "console")


class HttpGateway:
    """Generic form-POST gateway. Most BD bulk-SMS providers take api_key / senderid / number / message;
    check your provider's docs and adjust the field names or success check here."""

    def send(self, phone: str, message: str) -> SendResult:
        try:
            r = httpx.post(settings.sms_http_url, timeout=15, data={
                "api_key": settings.sms_api_key,
                "senderid": settings.sms_sender_id,
                "number": to_intl(phone),
                "message": message,
                "type": "unicode",  # Bangla needs unicode SMS
            })
            return SendResult(r.is_success, r.text)
        except httpx.HTTPError as e:
            return SendResult(False, f"error: {e}")


def gateway():
    return HttpGateway() if settings.sms_provider == "http" else ConsoleGateway()


def plan_quota(plan: str) -> int:
    return {"basic": settings.sms_quota_basic, "business": settings.sms_quota_business,
            "pro": settings.sms_quota_pro}.get(plan, settings.sms_quota_basic)
