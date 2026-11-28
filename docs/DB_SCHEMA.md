# Database schema (ERD)

Generate the exact SQL after the first `migrate`:
```
mysqldump -u root -p --no-data gamewala > docs/schema.sql          # Linux / VPS
C:\xampp\mysql\bin\mysqldump.exe -u root --no-data gamewala > docs\schema.sql   # Windows
```
Every business table also has `created_at, updated_at, created_by_id` and (soft-delete tables) `deleted_at, deleted_by_id, delete_reason`.

```mermaid
erDiagram
  ROLE ||--o{ ROLE : parent
  ROLE ||--o{ ROLEPERMISSION : has
  ROLE ||--o{ USER : assigned
  USER ||--o| EMPLOYEE : "is"
  USER ||--o| CUSTOMER : "customer login"
  CUSTOMER ||--o{ ONBOARDINGTOKEN : links
  CUSTOMER ||--o{ ADDRESS : saves
  CUSTOMER ||--o{ INVOICE : billed
  CUSTOMER ||--o{ ORDER : places
  CUSTOMER ||--o{ REPAIRJOB : owns
  CUSTOMER ||--o{ RETURNREQUEST : requests
  CUSTOMER ||--o{ EXCHANGEREQUEST : requests
  CUSTOMER ||--o{ SELLREQUEST : offers
  CUSTOMER }o--o{ TAG : tagged
  LEAD }o--o| CUSTOMER : converts
  LEAD ||--o{ FOLLOWUP : has
  CATEGORY ||--o{ CATEGORY : parent
  CATEGORY ||--o{ PRODUCT : contains
  BRAND ||--o{ PRODUCT : makes
  PRODUCT ||--o{ PRODUCTIMAGE : has
  PRODUCT ||--o{ PRODUCTVARIANT : has
  PRODUCT }o--o{ PRODUCT : compatible_with
  PRODUCT ||--o{ STOCKMOVEMENT : moves
  PRODUCT ||--o{ SERIALNUMBER : tracks
  SUPPLIER ||--o{ PURCHASERECORD : supplies
  PURCHASERECORD ||--o{ PURCHASEITEM : lines
  ORDER ||--o{ ORDERITEM : lines
  ORDER ||--o{ PAYMENT : paid_by
  INVOICE ||--o{ INVOICEITEM : lines
  INVOICE ||--o{ INVOICEPAYMENT : payments
  INVOICE ||--o{ CREDITNOTE : credited
  INVOICEITEM ||--o{ WARRANTYRECORD : warranty
  INVOICE }o--o| ORDER : from
  INVOICE }o--o| EXCHANGEREQUEST : adjusts
  REPAIRJOB }o--o| INVOICE : warranty_bill
  RETURNREQUEST }o--o| INVOICEITEM : of
  RETURNREQUEST }o--o| CREDITNOTE : refunds
  SHIPMENT ||--o{ SHIPMENTEVENT : events
  EMPLOYEE ||--o{ ATTENDANCEDAY : days
  EMPLOYEE ||--o{ RAWPUNCH : punches
  DEVICE ||--o{ RAWPUNCH : records
  EMPLOYEE ||--o{ LEAVEREQUEST : applies
  EMPLOYEE ||--o{ SALARYADJUSTMENT : adjustments
  PAYROLLRUN ||--o{ PAYSLIP : contains
  WATEMPLATE ||--o{ CAMPAIGN : used_by
  CAMPAIGN ||--o{ CAMPAIGNRECIPIENT : sends
  CONVERSATION ||--o{ WAMESSAGE : messages
```

Generic tables (content-type + object id): `core_statushistory` (timeline of repairs/returns/exchanges/sell/orders),
`core_attachment` (photos / proofs), `shipping_shipment` (shipment for any of those records).
Other: `audit_auditlog`, `notifications_messagelog` (Dev Outbox), `notifications_template`, `site_settings_setting`,
`site_settings_integrationconfig` (secrets encrypted), `billing_invoiceseries`, `core_sequence`, `payments_webhookevent`, `accounts_otpcode`.

Indexes: search/filter columns (`phone`, `status`, `date`, `created_at`, `sku`, `serial`, `awb`, `deleted_at` …) are indexed in the models.
