from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.blog.models import Post 

DELETE_METHOD = 'DELETE'

class IsAuthorOrStaffCanDelete(BasePermission):
    def has_object_permission(self, request: Request, view: APIView, obj: Post) -> bool: 
        if request.method in SAFE_METHODS:
            return True
        if request.method == DELETE_METHOD and request.user.is_staff:
            return True
        return obj.author_id == request.user.id
