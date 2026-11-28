# Integrations: MOCK vs LIVE

Each integration has a provider interface, a MOCK implementation (nothing leaves the server – messages appear in
**Admin → SMS / Email → Dev Outbox**, shipments/payments are simulated) and a LIVE implementation.
Mode priority: Admin → Settings → Integrations > `.env` (`<NAME>_MODE`) > MOCK. Secrets entered in the admin are encrypted (Fernet).

## SMS (India DLT)
* Providers: `msg91` (Flow API – create a Flow per DLT template, put Flow ID as the template's "DLT template ID"),
  `fast2sms` (DLT route – message id + variables), `generic_http` (any gateway with a GET URL, e.g. your yourbulksms / Dinstar setup:
  `SMS_URL_TEMPLATE=https://host/api?...&to={phone}&msg={text}&templateid={dlt}`).
* For every event (OTP, onboarding link, order, repair…) open **Admin → SMS / Email → Templates**, add an SMS template whose text
  **exactly matches** the DLT-approved text, set DLT ID and the variable order (e.g. `otp,minutes`).
* Verify: switch to LIVE, create a customer with your own number → link arrives. Check Delivery log for errors; failed messages can be retried.

## Email (SMTP)
Gmail: enable 2-step verification → App password → `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, mode LIVE. Used for profile links,
invoices (PDF attached), repair completed, leave approved/rejected, estimates, abandoned carts.

## Razorpay
* Dashboard → Settings → API keys (test keys first). Webhook URL `https://<domain>/api/webhooks/razorpay/`, events
  `payment.captured`, `payment.failed`, `order.paid`; copy the webhook secret.
* Flow: order created → `orders` API → Checkout popup → server verifies HMAC signature → webhook confirms (idempotent) → refunds from Admin → Payments.
* Manual UPI/bank: set UPI ID and bank details in Settings → Bank & UPI. Customer pays via QR, submits UTR (+screenshot); staff verify.

## Shiprocket
* Settings → API → create API user (email/password), note the pickup location name. Webhook (Settings → API → Webhooks):
  `https://<domain>/api/webhooks/shiprocket/` with header token = `SHIPROCKET_WEBHOOK_TOKEN`.
* Every shipment: draft → admin confirms + ticks *client confirmed* → Book (adhoc order or return order → AWB → pickup → label).
  Status updates arrive by webhook or `refresh_open_shipments` every 30 min and show on the customer tracking page.

## WhatsApp (Meta Cloud API)
* Meta Business verified → WhatsApp → API setup: phone number ID, WABA ID, permanent system-user token, app secret.
* Webhook: `https://<domain>/api/webhooks/whatsapp/`, verify token = your `WHATSAPP_VERIFY_TOKEN`, subscribe to `messages`.
* Templates: create in Admin → WhatsApp → Templates → Submit → wait for approval → Sync. Map transactional templates on
  Admin → SMS / Email → Templates (channel WhatsApp, "Approved WhatsApp template name" + variable order).
* 24 h rule: free text only within 24 h of the customer's last message; otherwise an approved template. Opt-out: customer sends STOP.

## Attendance machine (eSSL / ZKTeco)
* **Same network as server** (local testing): device mode *Pull over LAN*, IP + port 4370 → Test → Sync now.
* **Cloud VPS**: install `attendance-bridge/` on a shop PC (README inside) with a key from Machines & import → New key.
* **ADMS push**: on the device set server = your domain, port 443, path `/iclock/`; register its serial number in Admin.
* **Fallback**: import the machine's attendance export file.
* Map each staff member's machine user ID in HR → Employees.

## GST
Rates are per product → category → default in Settings → Invoice. Reports: Sales, GST summary (by rate, B2B/B2C, HSN),
B2B CSV in GSTR-1 style. **The owner's CA must verify rates, HSN codes, invoice format and filing.**
