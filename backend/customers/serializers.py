from rest_framework import serializers

from core.india import is_valid_gstin, is_valid_pin, normalize_phone, state_code_for
from core.serializers import GWSerializer

from .models import Address, Customer, CustomerNote


class CustomerSerializer(GWSerializer):
    tag_names = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Customer
        exclude = ["deleted_at", "deleted_by", "delete_reason", "user", "merged_into"]
        read_only_fields = ["profile_completed_at", "last_visit"]

    def get_tag_names(self, o):
        return [t.name for t in o.tags.all()]

    def validate_phone(self, v):
        p = normalize_phone(v)
        if not p:
            raise serializers.ValidationError("Enter a valid 10 digit Indian mobile number.")
        qs = Customer.all_objects.filter(phone=p)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A customer with this mobile already exists.")
        return p

    def validate_alt_phone(self, v):
        if v and not normalize_phone(v):
            raise serializers.ValidationError("Enter a valid mobile number.")
        return normalize_phone(v) if v else ""

    def validate_gstin(self, v):
        v = (v or "").strip().upper()
        if v and not is_valid_gstin(v):
            raise serializers.ValidationError("GSTIN is not valid (format or checksum).")
        return v

    def validate_pincode(self, v):
        if v and not is_valid_pin(v):
            raise serializers.ValidationError("Enter a valid 6 digit PIN code.")
        return v

    def validate(self, attrs):
        state = attrs.get("state")
        if state and not attrs.get("state_code"):
            attrs["state_code"] = state_code_for(state)
        gst = attrs.get("gstin")
        if gst:
            attrs["state_code"] = gst[:2]
        return attrs


class CustomerNoteSerializer(GWSerializer):
    class Meta:
        model = CustomerNote
        fields = ["id", "customer", "text", "created_at", "created_by_name"]


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ["id", "label", "name", "phone", "line1", "area", "city", "state", "pincode", "is_default"]

    def validate_phone(self, v):
        p = normalize_phone(v)
        if not p:
            raise serializers.ValidationError("Enter a valid mobile number.")
        return p

    def validate_pincode(self, v):
        if not is_valid_pin(v):
            raise serializers.ValidationError("Enter a valid 6 digit PIN code.")
        return v


class OnboardingSubmitSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    dob = serializers.DateField(required=False, allow_null=True)
    alt_phone = serializers.CharField(max_length=15, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    address_line1 = serializers.CharField(max_length=255)
    area = serializers.CharField(max_length=150, required=False, allow_blank=True)
    city = serializers.CharField(max_length=80)
    state = serializers.CharField(max_length=80)
    pincode = serializers.CharField(max_length=6)
    customer_type = serializers.ChoiceField(choices=Customer.Type.choices, default="individual")
    business_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    consent_terms = serializers.BooleanField()
    sms_opt_in = serializers.BooleanField(default=False)
    whatsapp_opt_in = serializers.BooleanField(default=False)
    preferred_language = serializers.ChoiceField(choices=[("en", "English"), ("hi", "Hindi")], default="en")

    def validate_consent_terms(self, v):
        if not v:
            raise serializers.ValidationError("Please accept the terms to continue.")
        return v

    def validate_pincode(self, v):
        if not is_valid_pin(v):
            raise serializers.ValidationError("Enter a valid 6 digit PIN code.")
        return v

    def validate_alt_phone(self, v):
        if v and not normalize_phone(v):
            raise serializers.ValidationError("Enter a valid mobile number.")
        return normalize_phone(v) if v else ""

    def validate_gstin(self, v):
        v = (v or "").strip().upper()
        if v and not is_valid_gstin(v):
            raise serializers.ValidationError("GSTIN is not valid. Please check it or leave it empty.")
        return v

    def validate(self, a):
        if a.get("customer_type") == "business" and not a.get("business_name"):
            raise serializers.ValidationError({"business_name": "Business name is required for business customers."})
        return a
