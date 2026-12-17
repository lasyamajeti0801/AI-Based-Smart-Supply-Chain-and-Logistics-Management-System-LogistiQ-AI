"""Serializers for Supplier management APIs."""

from pathlib import Path

from rest_framework import serializers

from suppliers.models import Supplier, SupplierContract, SupplierScorecard, SupplierStatus

ALLOWED_CONTRACT_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv"}
MAX_CONTRACT_BYTES = 10 * 1024 * 1024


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


class SupplierContractSerializer(serializers.ModelSerializer):
    """Serializer for supplier agreements and uploaded contract documents."""

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = SupplierContract
        fields = (
            "id",
            "organization",
            "supplier",
            "supplier_name",
            "contract_number",
            "title",
            "start_date",
            "end_date",
            "status",
            "sla_on_time_target",
            "document",
            "notes",
            "uploaded_by",
            "created_at",
        )
        read_only_fields = ("id", "organization", "uploaded_by", "created_at")

    def validate_document(self, value):
        if value is None:
            return value
        ext = Path(value.name).suffix.lower()
        if ext not in ALLOWED_CONTRACT_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported contract file extension '{ext}'. Allowed: {sorted(ALLOWED_CONTRACT_EXTENSIONS)}."
            )
        if value.size > MAX_CONTRACT_BYTES:
            raise serializers.ValidationError("Contract file exceeds 10 MB limit.")
        return value

    def validate(self, attrs: dict) -> dict:
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date cannot precede start date."})
        supplier = attrs.get("supplier")
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if supplier and org and supplier.organization_id != org.id:
            raise serializers.ValidationError({"supplier": "Supplier does not belong to your organization."})
        return attrs


class SupplierScorecardSerializer(serializers.ModelSerializer):
    """Serializer for supplier performance scorecards."""

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = SupplierScorecard
        fields = (
            "id",
            "organization",
            "supplier",
            "supplier_name",
            "period_label",
            "on_time_delivery_rate",
            "quality_acceptance_rate",
            "fulfillment_rate",
            "responsiveness_score",
            "composite_score",
            "evaluated_at",
        )
        read_only_fields = ("id", "organization", "composite_score", "evaluated_at")

    def validate_supplier(self, value: Supplier) -> Supplier:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if org and value.organization_id != org.id:
            raise serializers.ValidationError("Supplier does not belong to your organization.")
        return value
