"""Serializers for Supplier management APIs."""

from rest_framework import serializers

from suppliers.models import Supplier, SupplierStatus


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "contact_name",
            "contact_email",
            "phone",
            "address",
            "country",
            "status",
            "lead_time_days",
            "reliability_score",
            "payment_terms",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "organization", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if org:
            qs = Supplier.objects.filter(organization=org, code=code)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("Supplier code already exists in your organization.")
        return code


class SupplierRegistrationSerializer(serializers.ModelSerializer):
    """Self-service or admin-assisted supplier onboarding payload."""

    class Meta:
        model = Supplier
        fields = (
            "id",
            "name",
            "code",
            "contact_name",
            "contact_email",
            "phone",
            "address",
            "country",
            "lead_time_days",
            "payment_terms",
        )
        read_only_fields = ("id",)

    def create(self, validated_data: dict) -> Supplier:
        validated_data["status"] = SupplierStatus.PENDING
        return super().create(validated_data)
