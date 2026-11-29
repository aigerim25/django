from rest_framework.pagination import PageNumberPagination

from apps.blog.constants import POST_PAGE_SIZE

class PostPagination(PageNumberPagination):
    page_size = POST_PAGE_SIZE