from rest_framework import serializers

from .models import Plan, Subscription, Transaction


class PlanSerializer(serializers.ModelSerializer):
    feature_list = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = ["code", "name", "description", "feature_list", "price", "duration_days", "audience"]
        read_only_fields = fields

    def get_feature_list(self, obj) -> list[str]:
        return [line.strip() for line in obj.features.splitlines() if line.strip()]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Subscription
        fields = ["id", "plan", "status", "status_label", "starts_at", "ends_at", "auto_renew", "is_test"]
        read_only_fields = fields


class TransactionSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "reference",
            "plan_name",
            "amount",
            "currency",
            "status",
            "status_label",
            "provider",
            "is_test",
            "failure_reason",
            "created_at",
            "settled_at",
        ]
        read_only_fields = fields
