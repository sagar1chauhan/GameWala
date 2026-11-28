"""Default message texts. Admin can override each one in Admin → Notifications → Templates.
SMS texts must exactly match your DLT approved templates before going LIVE."""

DEFAULT_TEMPLATES = {
    "otp": {"sms": "{{otp}} is your GameWala OTP. Valid for {{minutes}} minutes. Do not share it with anyone. - GameWala"},
    "onboarding_link": {
        "sms": "Welcome to {{shop_name}}! Please complete your profile here: {{link}} (valid 48 hrs) - GameWala",
        "email_subject": "Complete your {{shop_name}} profile",
        "email": "Hello,\n\nThank you for visiting {{shop_name}}. Please complete your profile using this secure link "
                 "(valid for 48 hours):\n\n{{link}}\n\nRegards,\n{{shop_name}}\n{{shop_phone}}",
    },
    "profile_completed": {"inapp": "{{customer_name}} ({{customer_phone}}) completed their profile."},
    "order_placed": {
        "sms": "Thank you! Your {{shop_name}} order {{order_no}} of Rs.{{amount}} is placed. Track: {{link}} - GameWala",
        "email_subject": "Order {{order_no}} received",
        "email": "Hi {{customer_name}},\n\nWe have received your order {{order_no}} for ₹{{amount}}.\n"
                 "Payment: {{payment_status}}\n\nTrack it any time: {{link}}\n\nTeam {{shop_name}}",
        "whatsapp": "Hi {{customer_name}}, your order {{order_no}} (₹{{amount}}) is placed. Track: {{link}}",
    },
    "order_shipped": {
        "sms": "Your order {{order_no}} is shipped via {{courier}}. AWB {{awb}}. Track: {{link}} - GameWala",
        "whatsapp": "Your order {{order_no}} is shipped via {{courier}} (AWB {{awb}}). Track: {{link}}",
    },
    "order_delivered": {"sms": "Your order {{order_no}} has been delivered. Thank you for shopping with GameWala!"},
    "invoice_created": {
        "email_subject": "Your invoice {{invoice_no}} from {{shop_name}}",
        "email": "Hi {{customer_name}},\n\nPlease find attached invoice {{invoice_no}} dated {{date}} for ₹{{amount}}.\n"
                 "You can also download it here: {{link}}\n\nThank you,\n{{shop_name}}",
        "sms": "Invoice {{invoice_no}} for Rs.{{amount}} from {{shop_name}}: {{link}}",
        "whatsapp": "Invoice {{invoice_no}} for ₹{{amount}}: {{link}}",
    },
    "repair_status": {
        "sms": "Repair {{job_no}} ({{product}}): {{message}} Track: {{link}} - GameWala",
        "whatsapp": "Repair {{job_no}} ({{product}}): {{message}} Track: {{link}}",
        "email_subject": "Update on your repair {{job_no}}",
        "email": "Hi {{customer_name}},\n\n{{message}}\n\nRepair ID: {{job_no}}\nProduct: {{product}}\nTrack: {{link}}\n\n{{shop_name}}",
    },
    "repair_estimate": {
        "sms": "Repair {{job_no}}: estimated charges Rs.{{amount}}, ready in about {{days}} days. Approve: {{link}} - GameWala",
        "email_subject": "Estimate for repair {{job_no}}",
        "email": "Hi {{customer_name}},\n\nInspection of your {{product}} is complete.\nEstimated charges: ₹{{amount}}\n"
                 "Expected ready in {{days}} days (by {{expected_date}}).\n\nApprove or reject here: {{link}}\n\n{{shop_name}}",
    },
    "repair_completed": {
        "email_subject": "Your {{product}} repair is complete – {{job_no}}",
        "email": "Hi {{customer_name}},\n\nGood news! Your repair is complete.\n\nProduct: {{product}}\nRepair ID: {{job_no}}\n"
                 "Completed on: {{completed_date}}\nCharges: ₹{{amount}}\n\n{{delivery_instructions}}\n\n"
                 "Shop: {{shop_address}} · {{shop_phone}}\n\nThank you,\n{{shop_name}}",
        "sms": "Your {{product}} repair {{job_no}} is complete. Charges Rs.{{amount}}. {{delivery_instructions}} - GameWala",
        "whatsapp": "Your {{product}} repair {{job_no}} is complete. Charges ₹{{amount}}. {{delivery_instructions}}",
    },
    "return_status": {
        "sms": "Return {{ref}}: {{message}} - GameWala",
        "email_subject": "Return {{ref}} update",
        "email": "Hi {{customer_name}},\n\n{{message}}\n\nReturn ID: {{ref}}\nTrack: {{link}}\n\n{{shop_name}}",
    },
    "exchange_status": {
        "sms": "Exchange {{ref}}: {{message}} {{offer_link}} - GameWala",
        "email_subject": "Exchange / upgrade {{ref}} update",
        "email": "Hi {{customer_name}},\n\n{{message}}\n{{offer_link}}\n\nTrack: {{link}}\n\n{{shop_name}}",
    },
    "buyback_status": {
        "sms": "Sell request {{ref}}: {{message}} {{offer_link}} - GameWala",
        "email_subject": "Your sell request {{ref}}",
        "email": "Hi {{customer_name}},\n\n{{message}}\n{{offer_link}}\n\nTrack: {{link}}\n\n{{shop_name}}",
    },
    "leave_decision": {
        "email_subject": "Your leave request was {{decision}}",
        "email": "Hi {{staff_name}},\n\nYour {{leave_type}} leave from {{start}} to {{end}} ({{days}} day(s)) has been "
                 "{{decision}} by {{decided_by}}.\nRemarks: {{remarks}}\n\n{{shop_name}} HR",
        "sms": "Your leave {{start}} to {{end}} is {{decision}}. Remarks: {{remarks}} - GameWala",
        "inapp": "Leave {{start}} – {{end}} {{decision}}. {{remarks}}",
    },
    "payment_received": {"sms": "Received Rs.{{amount}} for {{ref}}. Thank you! - GameWala"},
    "abandoned_cart": {
        "email_subject": "You left something in your cart",
        "email": "Hi {{customer_name}},\n\nYour cart at {{shop_name}} is waiting: {{items}}\n\nComplete your order: {{link}}",
    },
    "follow_up_due": {"inapp": "Follow-up due: {{title}} ({{when}})"},
    "password_reset": {"email_subject": "Password reset", "email": "Your password was reset by {{by}}."},
}
