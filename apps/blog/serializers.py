from typing import Any

from apps.blog.models import Category, Tag, Post, Comment
from rest_framework.serializers import ModelSerializer, IntegerField

from apps.blog.models import Category, Post, Tag
from apps.auths.serializers import AuthorSerializer
from apps.blog.utils import unique_post_slug

class CategorySerializer(ModelSerializer):
    class Meta:
        model = Category 
        fields = ('id', 'name', 'slug')

class TagSerializer(ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name', 'slug')

class PostListSerializer(ModelSerializer):
    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    comments_count = IntegerField(read_only=True)

    class Meta:
        model = Post 
        fields = (
            'id',
            'title',
            'slug',
            'author',
            'category',
            'tags',
            'comments_count',
            'created_at',
        )
class PostDetailSerializer(PostListSerializer):
    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + ('body', 'updated_at')

class PostWriteSerializer(ModelSerializer):
    class Meta:
        model = Post
        fields = ('title', 'body', 'category', 'tags', 'status')
    def create(self, validated_data: dict[str, Any]) -> Post:
        validated_data['slug'] = unique_post_slug(validated_data['title'])
        return super().create(validated_data)
    
class CommentSerializer(ModelSerializer):
    author = AuthorSerializer(read_only=True)
    class Meta:
        model = Comment
        fields = ('id', 'author', 'body', 'created_at')