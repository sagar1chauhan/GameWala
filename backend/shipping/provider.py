"""Shiprocket API (live) and a simulator (mock)."""
import random
import secrets
from datetime import timedelta

import requests
from django.core.cache import cache
from django.utils import timezone

from site_settings.integrations import get_config, get_mode
from site_settings.service import get_setting

BASE = "https://apiv2.shiprocket.in/v1/external"

# Shiprocket status text → our status
STATUS_MAP = {
    "PICKUP SCHEDULED": "pickup_scheduled", "PICKUP GENERATED": "pickup_scheduled", "OUT FOR PICKUP": "pickup_scheduled",
    "PICKED UP": "picked_up", "SHIPPED": "in_transit", "IN TRANSIT": "in_transit", "REACHED AT DESTINATION HUB": "in_transit",
    "OUT FOR DELIVERY": "out_for_delivery", "DELIVERED": "delivered", "CANCELED": "cancelled", "CANCELLED": "cancelled",
    "RTO INITIATED": "rto", "RTO DELIVERED": "rto",
}


class ShiprocketError(Exception):
    pass


class Shiprocket:
    def __init__(self):
        self.cfg = get_config("shiprocket")

    def token(self):
        tok = cache.get("shiprocket_token")
        if tok:
            return tok
        r = requests.post(f"{BASE}/auth/login", json={"email": self.cfg.get("email"), "password": self.cfg.get("password")}, timeout=20)
        if r.status_code >= 300:
            raise ShiprocketError(f"Login failed: {r.text[:200]}")
        tok = r.json()["token"]
        cache.set("shiprocket_token", tok, 60 * 60 * 24 * 8)  # token valid 10 days
        return tok

    def _req(self, method, path, **kw):
        r = requests.request(method, f"{BASE}{path}", headers={"Authorization": f"Bearer {self.token()}"}, timeout=30, **kw)
        if r.status_code >= 300:
            raise ShiprocketError(r.text[:500])
        return r.json()

    def serviceability(self, pickup, delivery, weight, cod=False):
        data = self._req("GET", "/courier/serviceability/", params={"pickup_postcode": pickup, "delivery_postcode": delivery,
                                                                    "weight": float(weight), "cod": 1 if cod else 0})
        couriers = (data.get("data") or {}).get("available_courier_companies") or []
        return [{"courier_id": c.get("courier_company_id"), "name": c.get("courier_name"), "rate": c.get("rate"),
                 "etd": c.get("etd"), "days": c.get("estimated_delivery_days")} for c in couriers]

    def create(self, sh):
        biz = get_setting("business")
        common = {"order_id": f"{sh.ref}-{sh.pk}", "order_date": timezone.localtime().strftime("%Y-%m-%d %H:%M"),
                  "length": sh.length_cm, "breadth": sh.breadth_cm, "height": sh.height_cm, "weight": float(sh.weight_kg),
                  "sub_total": float(sh.declared_value),
                  "order_items": [{"name": i.get("name", "Item")[:100], "sku": i.get("sku") or f"SKU{n}", "units": int(i.get("qty", 1)),
                                   "selling_price": float(i.get("price", 0))} for n, i in enumerate(sh.items or [{"name": sh.ref}])]}
        if sh.sr_order_id.isdigit() and sh.sr_shipment_id:
            data = {"order_id": sh.sr_order_id, "shipment_id": sh.sr_shipment_id}  # retry: order already in Shiprocket, only AWB failed
        elif sh.direction == "forward":
            body = {**common, "pickup_location": self.cfg.get("pickup_location") or "Primary",
                    "billing_customer_name": sh.name, "billing_last_name": "", "billing_address": sh.address,
                    "billing_city": sh.city, "billing_pincode": sh.pincode, "billing_state": sh.state, "billing_country": "India",
                    "billing_email": "", "billing_phone": sh.phone, "shipping_is_billing": True,
                    "payment_method": "COD" if sh.cod_amount else "Prepaid"}
            if self.cfg.get("channel_id"):
                body["channel_id"] = self.cfg["channel_id"]
            data = self._req("POST", "/orders/create/adhoc", json=body)
        else:
            body = {**common, "pickup_customer_name": sh.name, "pickup_address": sh.address, "pickup_city": sh.city,
                    "pickup_state": sh.state, "pickup_country": "India", "pickup_pincode": sh.pincode, "pickup_phone": sh.phone,
                    "shipping_customer_name": biz.get("shop_name"), "shipping_address": f"{biz.get('address_line1')}, {biz.get('address_line2')}",
                    "shipping_city": biz.get("city"), "shipping_state": biz.get("state"), "shipping_country": "India",
                    "shipping_pincode": get_setting("store").get("pickup_pincode") or biz.get("pincode"), "shipping_phone": biz.get("phone"),
                    "payment_method": "Prepaid"}
            data = self._req("POST", "/orders/create/return", json=body)
        sh.sr_order_id, sh.sr_shipment_id = str(data.get("order_id", "")), str(data.get("shipment_id", ""))
        awb = self._req("POST", "/courier/assign/awb", json={"shipment_id": sh.sr_shipment_id, **({"courier_id": sh.courier_id} if sh.courier_id else {})})
        resp = (awb.get("response") or {}).get("data") or {}
        sh.awb, sh.courier = resp.get("awb_code", ""), resp.get("courier_name", sh.courier)
        if sh.direction == "forward":
            self._req("POST", "/courier/generate/pickup", json={"shipment_id": [sh.sr_shipment_id]})
            lab = self._req("POST", "/courier/generate/label", json={"shipment_id": [sh.sr_shipment_id]})
            sh.label_url = lab.get("label_url", "")
        sh.tracking_url = f"https://shiprocket.co/tracking/{sh.awb}" if sh.awb else ""
        return "pickup_scheduled"

    def cancel(self, sh):
        """Cancel in Shiprocket too. Works only before the courier picks it up."""
        if sh.sr_order_id and str(sh.sr_order_id).isdigit():
            return self._req("POST", "/orders/cancel", json={"ids": [int(sh.sr_order_id)]})
        if sh.awb:
            return self._req("POST", "/orders/cancel/shipment/awbs", json={"awbs": [sh.awb]})
        return None

    def track(self, sh):
        data = self._req("GET", f"/courier/track/awb/{sh.awb}")
        td = (data.get("tracking_data") or {})
        acts = td.get("shipment_track_activities") or []
        events = [{"status": a.get("sr-status-label") or a.get("activity", ""), "description": a.get("activity", ""),
                   "location": a.get("location", ""), "at": a.get("date")} for a in acts]
        cur = ((td.get("shipment_track") or [{}])[0] or {}).get("current_status", "")
        return STATUS_MAP.get((cur or "").upper()), events


class MockShiprocket:
    """Simulator: books instantly and moves one step forward on each 'track' call."""

    FLOW = ["pickup_scheduled", "picked_up", "in_transit", "out_for_delivery", "delivered"]

    def serviceability(self, pickup, delivery, weight, cod=False):
        if not str(delivery).isdigit() or len(str(delivery)) != 6:
            return []
        base = 60 + float(weight) * 35
        return [{"courier_id": "1", "name": "Delhivery Surface (mock)", "rate": round(base, 2), "etd": "4-6 days", "days": 5},
                {"courier_id": "2", "name": "Blue Dart Air (mock)", "rate": round(base * 1.8, 2), "etd": "2-3 days", "days": 2}]

    def create(self, sh):
        sh.sr_order_id = "MOCK" + secrets.token_hex(4)
        sh.sr_shipment_id = str(random.randint(10 ** 7, 10 ** 8))
        sh.awb = "MOCKAWB" + str(random.randint(10 ** 8, 10 ** 9))
        sh.courier = sh.courier or "Delhivery Surface (mock)"
        sh.tracking_url = ""
        sh.pickup_date = timezone.localdate() + timedelta(days=1)
        return "pickup_scheduled"

    def cancel(self, sh):
        return None  # simulator: nothing to cancel remotely

    def track(self, sh):
        try:
            idx = self.FLOW.index(sh.status)
        except ValueError:
            return None, []
        if idx + 1 >= len(self.FLOW):
            return None, []
        nxt = self.FLOW[idx + 1]
        return nxt, [{"status": nxt, "description": nxt.replace("_", " ").title() + " (simulated)", "location": "Indore",
                      "at": timezone.now().isoformat()}]


def provider():
    return (Shiprocket(), "LIVE") if get_mode("shiprocket") == "LIVE" else (MockShiprocket(), "MOCK")