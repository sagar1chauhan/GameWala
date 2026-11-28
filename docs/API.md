# API

Live OpenAPI / Swagger: **`/api/docs/`** (schema at `/api/schema/`). All staff endpoints need a session (POST `/api/auth/login/`)
and the `X-CSRFToken` header (cookie `csrftoken`, fetch `/api/auth/csrf/` first). Lists are paginated:
`{count, page, pages, page_size, results}` with `?page=&page_size=&search=&ordering=&<field>=`; every list has `/export/` (CSV) and
`bulk_delete/`; workflow models have `/{id}/set-status/`, `/{id}/history/`, `/{id}/attachments/`.

| Area | Endpoints |
|---|---|
| Auth | `auth/login`, `auth/logout`, `auth/me`, `auth/change-password`, `auth/otp/request`, `auth/otp/verify`, `auth/2fa/*`, `staff-directory/` |
| Admin | `staff/`, `roles/` (+`/{id}/matrix/`), `rbac/modules/`, `audit/`, `trash/`, `trash/{type}/{id}/restore|purge/`, `settings/{section}/`, `settings/integrations/`, `upload/` |
| Catalog | `catalog/products/` (+`lookup`, `import`, `bulk-update`, `{id}/duplicate|images|variants`), `catalog/categories|brands|collections|reviews|game-titles/`, `inventory/movements|purchases|suppliers|serials|locations/` |
| CMS | `cms/banners|sections|pages|faqs|testimonials|messages/` |
| Sales | `billing/invoices/` (+`{id}/finalize|payments|cancel|credit-note|pdf|share`), `billing/credit-notes/`, `billing/tax-rates/`, `billing/warranties/`, `reports/{sales|gst|payments|dues|daily_closing}/`, `dashboard/` |
| Customers | `customers/` (+`quick-create`, `search`, `restore-deleted`, `{id}/resend-link|merge|notes|c360`), `crm/leads|follow-ups|tags/`, `crm/segments/` |
| Service | `repairs/` (+`warranty-lookup`, `my-jobs`, `{id}/assign|send-estimate|make-invoice`), `returns/` (+`source-lookup`), `exchanges/` (+`send-offer|make-invoice`), `sell-requests/` (+`send-offer|pay`) |
| Commerce | `orders/` (+`{id}/full|make-invoice`), `payments/` (+`verify|reject|refund`), `coupons/`, `shipments/` (+`rates`, `{id}/confirm|book|refresh|cancel`) |
| Messaging | `notifications/templates|logs/`, `notifications/mine/`, `whatsapp/templates|campaigns|conversations|quick-replies/` |
| HR | `hr/departments|shifts|holidays|leave-types|employees|leaves|adjustments|payroll|payslips/`, `hr/me/`, `hr/my-payslips/`, `attendance/devices|punches|days|corrections/`, `attendance/me/`, `attendance/import/`, `attendance/bridge-keys/` |
| Store (public) | `store/categories|products|products/{slug}|recommendations|reviews|suggest|brands|game-lists|home|pages|faqs|contact|pin-check|cart/quote|checkout|orders/{no}[/razorpay|/upi|/manual-payment]` |
| Public links | `public/onboarding/{token}/`, `public/estimate/{token}/`, `public/offer/{kind}/{token}/`, `public/invoice/{token}/pdf/`, `public/track/` |
| Portal (customer) | `portal/profile|overview|addresses|wishlist|purchases|invoices/{id}/pdf|repairs|returns|exchanges|sell|timeline/{kind}/{id}/` |
| Machines | `attendance/bridge/push/` (X-Bridge-Key), `/iclock/cdata` (ADMS) |
| Webhooks | `webhooks/razorpay/` (X-Razorpay-Signature), `webhooks/shiprocket/` (x-api-key), `webhooks/whatsapp/` (verify token + X-Hub-Signature-256) |
