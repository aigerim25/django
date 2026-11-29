from typing import Any 

from rest_framework.decorators import action 
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.status import HTTP_201_CREATED, HTTP_200_OK
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.auths.constants import (
    ACCESS_TOKEN_HEADER,
    ACCESS_TOKEN_KEY,
    REFRESH_TOKEN_HEADER,
)
from apps.auths.serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.common.mixins import ValidationMixin

class UserViewSet(ValidationMixin, ViewSet):
    @action(
        detail=False,
        methods=['post'],
        url_path='register',
        permission_classes=[AllowAny],
        authentication_classes=[],
    )
    def register(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(RegisterSerializer)
        serializer.save()
        return Response(serializer.data, status=HTTP_201_CREATED)
    
    @action(
        detail=False,
        methods=['post'],
        url_path='login',
        permission_classes=[AllowAny],
        authentication_classes=[],
    )
    def login(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(LoginSerializer)
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        headers = {
            ACCESS_TOKEN_HEADER: str(refresh.access_token),
            REFRESH_TOKEN_HEADER: str(refresh),
        }
        return Response(
            UserSerializer(user).data,
            status = HTTP_200_OK,
            headers = headers,
        )
    @action(detail=False, methods=['get','patch'], url_path='me')
    def me(self, request: Request) -> Response:
        if request.method == 'GET':
            return Response(UserSerializer(request.user).data)
            serializer = self.get_valid_serializer(
                UserSerializer, instance = request.user, partial=True,
            )
            serializer.save()
            return Response(serializer.data)

class TokenRefreshHeaderView(TokenRefreshView):
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        response = super().post(request, *args, **kwargs)
        response[ACCESS_TOKEN_HEADER] = response.data.pop(ACCESS_TOKEN_KEY)
        return response