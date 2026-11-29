from django.utils.text import slugify

from apps.blog.constants import (
    FALLBACK_SLUG,
    SLUG_SUFFIX_RESERVE,
    SLUG_SUFFIX_START,
)
from apps.blog.models import Post

def unique_post_slug(title: str) -> str:
    max_length = Post._meta.get_field('slug').max_length
    base = slugify(title)[:max_length - SLUG_SUFFIX_RESERVE].strip('-') or FALLBACK_SLUG
    used_slugs = set(
        Post.objects.filter(slug__startswith=base).values_list('slug', flat=True)
    )
    slug = base
    number = SLUG_SUFFIX_START
    while slug in used_slugs:
        slug = f'{base}-{number}'
        number += 1
    return slug    