from typing import Any 

from rest_framework.serializers import (
    CharField,
    EmailField,
    ModelSerializer,
    Serializer,
    ValidationError,
)
from django.contrib.auth import password_validation
from apps.auths.constants import ERROR_EMAIL_TAKEN, ERROR_INVALID_CREDENTIALS
from apps.auths.models import User

class UserSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'last_name')
        read_only_fields = ('id', 'email')

class AuthorSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'first_name', 'last_name')

class RegisterSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'last_name', 'password')
        extra_kwargs = {
            'password': {'write_only': True},
            'email': {'validators': []},
        }
    def validate_email(self, value: str) -> str:
        email = value.lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(ERROR_EMAIL_TAKEN)
        return email    

    def validate_password(self, value: str) -> str:
        password_validation.validate_password(value)
        return value

    def create(self, validated_data: dict[str, Any]) -> User:
        return User.objects.create_user(**validated_data)            

class LoginSerializer(Serializer):
    email = EmailField()
    password = CharField(write_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = User.objects.filter(email__iexact=attrs['email']).first()
        if (
            user is None
            or not user.is_active
            or not user.check_password(attrs['password'])
        ):
            raise ValidationError(ERROR_INVALID_CREDENTIALS)
        attrs['user'] = user
        return attrs