from rest_framework import serializers


class StrictSerializerMixin:
    """Reject undeclared request properties instead of silently accepting them."""

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            allowed = {name for name, field in self.fields.items() if not field.read_only}
            extra = set(data.keys()) - allowed
            if extra:
                raise serializers.ValidationError(
                    {"detail": "Unexpected field(s): " + ", ".join(sorted(extra))}
                )
        return super().to_internal_value(data)


class StrictSerializer(StrictSerializerMixin, serializers.Serializer):
    pass


class StrictModelSerializer(StrictSerializerMixin, serializers.ModelSerializer):
    pass
