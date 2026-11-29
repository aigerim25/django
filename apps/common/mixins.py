from typing import Any

from rest_framework.generics import get_object_or_404
from rest_framework.request import Request
from rest_framework.serializers import BaseSerializer

from django.db.models import Model, QuerySet 

class ObjectMixin:
    def get_object_or_404(self, queryset: QuerySet, **filters: Any) -> Model:
        return get_object_or_404(queryset, **filters)

class ValidationMixin:
    request: Request

    def get_valid_serializer(
        self,
        serializer_class: type[BaseSerializer],
        instance: Model | None = None,
        partial: bool = False,
    ) -> BaseSerializer:
        serializer = serializer_class(
            instance=instance,
            data=self.request.data,
            partial=partial,
            context={'request': self.request},
        )

        serializer.is_valid(raise_exception=True)
        return serializer


