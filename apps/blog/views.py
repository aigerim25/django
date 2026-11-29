from django.shortcuts import render
from django.core.cache import cache 
from rest_framework.decorators import action 
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import ViewSet
from rest_framework.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT
from apps.blog.permissions import IsAuthorOrStaffCanDelete
from apps.blog.tasks import send_new_comment_email
from django.db.models import Count, Model, Q, QuerySet

from apps.blog.constants import CATEGORY_QUERY_PARAM
from apps.blog.models import Category, Tag, Post, Comment
from apps.blog.pagination import PostPagination
from apps.blog.serializers import (
    CategorySerializer, 
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from apps.blog.constants import (
    CACHE_TIMEOUT,
    CATEGORIES_CACHE_KEY,
    CATEGORY_QUERY_PARAM,
    TAGS_CACHE_KEY,
)
from apps.common.mixins import ObjectMixin, ValidationMixin

ID_REGEX = r'\d+'
class ListViewSet(ViewSet):
    permission_classes = [AllowAny]
    model: type[Model]
    serializer_class: type[BaseSerializer]

    def list(self, request: Request) -> Response:
        queryset = self.model.objects.order_by('name')
        data = self.serializer_class(queryset, many=True).data
        return Response(data)

class CategoryViewSet(ListViewSet):
    model = Category
    serializer_class = CategorySerializer

class TagViewSet(ListViewSet):
    model = Tag
    serializer_class = TagSerializer

def posts_with_relations() -> QuerySet[Post]:
    return (
        Post.objects
        .select_related('author', 'category')
        .prefetch_related('tags')
        .annotate(comments_count=Count('comment'))
    ) 
class PostViewSet(ObjectMixin, ValidationMixin, ViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrStaffCanDelete]
    lookup_value_regex = ID_REGEX

    def get_visible_posts(self) -> QuerySet[Post]:
        visible = Q(status=Post.Status.PUBLISHED)
        if self.request.user.is_authenticated:
            visible |= Q(author=self.request.user)
        return posts_with_relations().filter(visible)

    def get_post(self, pk: str) -> Post:
        post = self.get_object_or_404(self.get_visible_posts(), pk=pk)
        self.check_object_permissions(self.request, post)
        return post

    def get_post_response_data(self, post: Post) -> dict:
        post = posts_with_relations().get(pk=post.pk)
        return PostDetailSerializer(post).data

    def create(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(PostWriteSerializer)
        post = serializer.save(author=request.user)
        return Response(self.get_post_response_data(post), status = HTTP_201_CREATED)   

    def partial_update(self, request: Request, pk:str) -> Response:
        post = self.get_post(pk)
        serializer = self.get_valid_serializer(
            PostWriteSerializer, instance=post, partial=True,
        )
        post = serializer.save()
        return Response(self.get_post_response_data(post))

    def destroy(self, request: Request, pk:str) -> Response:
        post = self.get_post(pk)
        post.delete()
        return Response(status=HTTP_204_NO_CONTENT)

    def list(self, request: Request) -> Response:
        posts = (
            posts_with_relations()
            .filter(status=Post.Status.PUBLISHED)
            .order_by('-created_at', '-id')
        )        
        category_slug = request.query_params.get(CATEGORY_QUERY_PARAM)
        if category_slug:
            posts = posts.filter(category__slug=category_slug)

        paginator = PostPagination()
        page = paginator.paginate_queryset(posts, request, view=self)
        serializer = PostListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def retrieve(self, request: Request, pk: str) -> Response:
        post = self.get_post(pk)
        return Response(PostDetailSerializer(post).data)

    @action(
        detail=True,
        methods=['get', 'post'],
        url_path='comments',
        permission_classes=[IsAuthenticatedOrReadOnly],
    )
    def comments(self, request: Request, pk: str) -> Response:
        published = Post.objects.filter(status=Post.Status.PUBLISHED)
        post = self.get_object_or_404(published, pk=pk)

        if request.method == 'GET':
            comments = (
                Comment.objects
                .filter(post=post)
                .select_related('author')
                .order_by('created_at', 'id')
            )
            return Response(CommentSerializer(comments, many=True).data)

        serializer = self.get_valid_serializer(CommentSerializer)
        comment = serializer.save(post=post, author=request.user)
        if post.author_id != request.user_id:
            send_new_comment_email.delay(comment_id)
        return Response(serializer.data, status=HTTP_201_CREATED)

class CachedListViewSet(ViewSet):
    permission_classes = [AllowAny]
    model: type[Model]
    serializer_class: type[BaseSerializer]
    cache_key: str

    def list(self, request: Request) -> Response:
        data = cache.get(self.cache_key)
        if data is None:
            queryset = self.model.objects.order_by('name')
            data = self.serializer_class(queryset, many=True).data
            cache.set(self.cache_key, data, CACHE_TIMEOUT)
        return Response(data)

class CategoryViewSet(CachedListViewSet):
    model = Category
    serializer_class = CategorySerializer
    cache_key = CATEGORIES_CACHE_KEY

class TagViewSet(CachedListViewSet):
    model = Tag
    serializer_class = TagSerializer
    cache_key = TAGS_CACHE_KEY