from collections.abc import Callable
from typing import Any

from datetime import date, timedelta

from django.db import transaction
from django.db.models import (
    Avg,
    Case,
    Count,
    DateField,
    Exists,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)

from django.utils import timezone
from django.db.models.functions import Coalesce, Concat, TruncMonth

from django.utils.text import slugify

from apps.auths.models import User
from apps.blog.models import Category, Post, Comment, Tag

NEWEST_POSTS_LIMIT = 5
PAGE_SIZE = 10
FIRST_PAGE = 1
EDIT_THRESHOLD = timedelta(hours=1)
UNCATEGORIZED = 'Uncategorized'
AVERAGE_PRECISION = 2
TOP_AUTHORS_LIMIT = 5
HOT_MIN_COMMENTS = 10
NORMAL_MIN_COMMENTS = 3
POPULARITY_HOT = 'hot'
POPULARITY_NORMAL = 'normal'
POPULARITY_QUIET = 'quiet'
FULL_NAME_SEPARATOR = ' '
FEED_LIMIT = 50
FEED_SEPARATOR = ' | '
NEWEST_WITH_TAGS_LIMIT = 20
TAGS_SEPARATOR = ', '

#levels
def categories_by_name() -> QuerySet[Category]:
    """All categories, A → Z."""
    return Category.objects.order_by('name')


def published_posts() -> QuerySet[Post]:
    """Published posts, newest first."""
    return Post.objects.filter(status=Post.Status.PUBLISHED).order_by('-created_at')


def newest_published_posts() -> QuerySet[Post]:
    """The 5 newest published posts. Slicing becomes LIMIT in SQL."""
    return published_posts()[:NEWEST_POSTS_LIMIT]


def post_by_slug(slug: str) -> Post | None:
    """The post with this slug or None. first() never raises DoesNotExist."""
    return Post.objects.filter(slug=slug).first()


def active_users_count() -> int:
    """Number of active users, staff not counted. count() runs COUNT(*) in SQL."""
    return User.objects.filter(is_active=True, is_staff=False).count()


def has_drafts() -> bool:
    """True if there is at least one draft. exists() runs SELECT 1 ... LIMIT 1."""
    return Post.objects.filter(status=Post.Status.DRAFT).exists()


def published_posts_page(page: int) -> QuerySet[Post]:
    """One page (10 posts) of published posts: LIMIT 10 OFFSET (page - 1) * 10."""
    start = (max(page, FIRST_PAGE) - FIRST_PAGE) * PAGE_SIZE
    return published_posts()[start:start + PAGE_SIZE]
def posts_with_word_in_title(word: str) -> QuerySet[Post]:
    """Posts whose title contains the word, any letter case."""
    return Post.objects.filter(title__icontains=word)


def users_with_email_domain(domain: str) -> QuerySet[User]:
    """Users whose email ends with @domain."""
    return User.objects.filter(email__iendswith=f'@{domain}')


def posts_without_category() -> QuerySet[Post]:
    """Posts with category = NULL."""
    return Post.objects.filter(category__isnull=True)


def categories_by_slugs(slugs: list[str]) -> QuerySet[Category]:
    """Categories whose slug is in the list (SQL IN)."""
    return Category.objects.filter(slug__in=slugs)


def posts_in_month(year: int, month: int) -> QuerySet[Post]:
    """Posts created in this month of this year."""
    return Post.objects.filter(created_at__year=year, created_at__month=month)


def posts_last_days(days: int) -> QuerySet[Post]:
    """Posts created in the last `days` days."""
    return Post.objects.filter(created_at__gte=timezone.now() - timedelta(days=days))


def posts_between(start: date, end: date) -> QuerySet[Post]:
    """Posts created from start to end, both days included.

    Trap: created_at__range=(start, end) compares with midnight at the
    beginning of `end`. __date takes only the date part first.
    """
    return Post.objects.filter(created_at__date__range=(start, end))

def author_published_posts(email: str) -> QuerySet[Post]:
    """Published posts of the author with this email (JOIN to the user table)."""
    return Post.objects.filter(
        author__email__iexact=email,
        status=Post.Status.PUBLISHED,
    )


def posts_with_tag(tag_slug: str) -> QuerySet[Post]:
    """Posts that have the tag with this slug."""
    return Post.objects.filter(tags__slug=tag_slug)

def comments_in_category(category_slug: str) -> QuerySet[Comment]:
    """Comments on posts of this category: comment → post → category."""
    return Comment.objects.filter(post__category__slug=category_slug)


def users_with_published_posts() -> QuerySet[User]:
    """Users with at least one published post.

    The JOIN repeats a user once for every published post,
    distinct() removes the repeats.
    """
    return User.objects.filter(post__status=Post.Status.PUBLISHED).distinct()


def posts_without_tags() -> QuerySet[Post]:
    """Posts that have no tags (LEFT JOIN ... WHERE tag_id IS NULL)."""
    return Post.objects.filter(tags__isnull=True)


def users_without_comments() -> QuerySet[User]:
    """Users who never wrote a comment."""
    return User.objects.filter(comment__isnull=True)


def posts_with_both_tags(first_slug: str, second_slug: str) -> QuerySet[Post]:
    """Posts that have both tags.

    Trap: filter(tags__slug__in=[a, b]) means "a OR b".
    filter(tags__slug=a, tags__slug=b) in one call is impossible: one tag row
    can't have two slugs. Two filter() calls make two separate JOINs,
    one for each tag.
    """
    return Post.objects.filter(tags__slug=first_slug).filter(tags__slug=second_slug)

def search_posts(text: str) -> QuerySet[Post]:
    """Posts with the text in the title OR in the body."""
    return Post.objects.filter(Q(title__icontains=text) | Q(body__icontains=text))


def published_posts_missing_info() -> QuerySet[Post]:
    """Published posts without a category OR without tags.

    The JOIN to tags repeats a post with many tags, so distinct().
    """
    return (
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .filter(Q(category__isnull=True) | Q(tags__isnull=True))
        .distinct()
    )


def edited_posts() -> QuerySet[Post]:
    """Posts edited more than 1 hour after creation: F compares two columns."""
    return Post.objects.filter(updated_at__gt=F('created_at') + EDIT_THRESHOLD)


def comments_by_post_author() -> QuerySet[Comment]:
    """Comments that the post's author wrote under their own post."""
    return Comment.objects.filter(author=F('post__author'))


def comments_before_post() -> QuerySet[Comment]:
    """Comments created before their post. Must be empty."""
    return Comment.objects.filter(created_at__lt=F('post__created_at'))

def published_authors_emails() -> list[str]:
    """Unique emails of authors with published posts, A → Z.

    distinct() + order_by(): we sort only by the selected column,
    otherwise the sort column is added to SELECT DISTINCT and repeats return.
    """
    return list(
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .values_list('author__email', flat=True)
        .distinct()
        .order_by('author__email')
    )


def published_posts_overview() -> list[dict[str, Any]]:
    """title, author_email, category_name for every published post.

    Coalesce returns the first value that is not NULL.
    """
    return list(
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .order_by('-created_at')
        .values(
            'title',
            author_email=F('author__email'),
            category_name=Coalesce('category__name', Value(UNCATEGORIZED)),
        )
    )

def posts_stats() -> dict[str, Any]:
    """Counts and first/last dates of posts in one SQL query."""
    return Post.objects.aggregate(
        total=Count('id'),
        published=Count('id', filter=Q(status=Post.Status.PUBLISHED)),
        drafts=Count('id', filter=Q(status=Post.Status.DRAFT)),
        first_post_at=Min('created_at'),
        last_post_at=Max('created_at'),
    )


def average_comments_per_post() -> float:
    """Average number of comments on a published post.

    Step 1 (annotate): comments of every post, 0 included.
    Step 2 (aggregate): average of those numbers. Django puts step 1
    into a subquery, so it is still one SQL query.
    """
    result = (
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .annotate(comment_count=Count('comment'))
        .aggregate(average=Avg('comment_count', default=0.0))
    )
    return round(float(result['average']), AVERAGE_PRECISION)

def categories_with_post_count() -> QuerySet[Category]:
    """Every category with post_count. Most posts first, then by name."""
    return (
        Category.objects
        .annotate(post_count=Count('post'))
        .order_by('-post_count', 'name')
    )


def categories_with_published_count() -> QuerySet[Category]:
    """Every category with published_count, categories with 0 included.

    Trap: filter(post__status=...).annotate(...) drops categories with
    0 published posts. Count(filter=...) counts only matching rows
    but keeps every group.
    """
    return (
        Category.objects
        .annotate(
            published_count=Count('post', filter=Q(post__status=Post.Status.PUBLISHED)),
        )
        .order_by('-published_count', 'name')
    )


def top_authors() -> QuerySet[User]:
    """Top 5 users by number of published posts."""
    return (
        User.objects
        .annotate(
            published_count=Count('post', filter=Q(post__status=Post.Status.PUBLISHED)),
        )
        .order_by('-published_count', 'email')[:TOP_AUTHORS_LIMIT]
    )


def popular_tags(min_posts: int) -> QuerySet[Tag]:
    """Tags used in at least `min_posts` posts. filter after annotate = HAVING."""
    return (
        Tag.objects
        .annotate(post_count=Count('posts'))
        .filter(post_count__gte=min_posts)
        .order_by('-post_count', 'name')
    )


def posts_per_status() -> list[dict[str, Any]]:
    """Number of posts for each status. values() before annotate() = GROUP BY status."""
    return list(
        Post.objects
        .values('status')
        .annotate(count=Count('id'))
        .order_by('status')
    )


def users_activity() -> QuerySet[User]:
    """Every user with post_count and comment_count.

    Trap: two JOINs to two "many" tables multiply the rows
    (4 posts × 26 comments = 104 rows). distinct=True counts
    every post and every comment only once.
    """
    return (
        User.objects
        .annotate(
            post_count=Count('post', distinct=True),
            comment_count=Count('comment', distinct=True),
        )
        .order_by('email')
    )

def search_users_by_full_name(text: str) -> QuerySet[User]:
    """Users whose "First Last" contains the text. The name is built in SQL."""
    return (
        User.objects
        .annotate(full_name=Concat('first_name', Value(FULL_NAME_SEPARATOR), 'last_name'))
        .filter(full_name__icontains=text)
    )


def published_posts_per_month() -> list[dict[str, Any]]:
    """Number of published posts in each month, oldest month first."""
    return list(
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .annotate(month=TruncMonth('created_at', output_field=DateField()))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )


def posts_with_popularity() -> QuerySet[Post]:
    """Every post with comment_count and popularity (hot / normal / quiet).

    When conditions are checked from top to bottom, the first match wins.
    """
    return (
        Post.objects
        .annotate(comment_count=Count('comment'))
        .annotate(
            popularity=Case(
                When(comment_count__gte=HOT_MIN_COMMENTS, then=Value(POPULARITY_HOT)),
                When(comment_count__gte=NORMAL_MIN_COMMENTS, then=Value(POPULARITY_NORMAL)),
                default=Value(POPULARITY_QUIET),
            ),
        )
        .order_by('-comment_count')
    )

def get_or_create_tag(name: str) -> tuple[Tag, bool]:
    """The tag with this name; created if it does not exist.

    Search by slug: "Django ORM" and "django orm" give the same slug,
    and the slug is unique. defaults are used only when creating.
    """
    return Tag.objects.get_or_create(slug=slugify(name), defaults={'name': name})


def publish_old_drafts(days: int) -> int:
    """Publish drafts older than `days` days with one UPDATE.

    update() does not call save(), so auto_now does not work:
    updated_at is set by hand.
    """
    now = timezone.now()
    return Post.objects.filter(
        status=Post.Status.DRAFT,
        created_at__lt=now - timedelta(days=days),
    ).update(status=Post.Status.PUBLISHED, updated_at=now)


def tag_category_posts(category_slug: str, tag_slug: str) -> int:
    """Add the tag to every post of the category.

    add() skips posts that already have the tag, so nothing is doubled.
    """
    tag = Tag.objects.get(slug=tag_slug)
    post_ids = list(
        Post.objects.filter(category__slug=category_slug).values_list('pk', flat=True)
    )
    tag.posts.add(*post_ids)
    return len(post_ids)


def merge_categories(source_slug: str, target_slug: str) -> int:
    """Move posts from source to target, then delete source.

    Order matters: category has on_delete=SET_NULL, so deleting the
    source first would leave its posts without a category.
    """
    if source_slug == target_slug:
        return 0
    source = Category.objects.filter(slug=source_slug).first()
    if source is None:
        return 0
    target = Category.objects.get(slug=target_slug)
    with transaction.atomic():
        moved = Post.objects.filter(category=source).update(category=target)
        source.delete()
    return moved


def delete_inactive_users_comments() -> int:
    """Delete all comments of inactive users, return how many.

    delete() returns (total, {model label: count}).
    """
    _, deleted_per_model = Comment.objects.filter(author__is_active=False).delete()
    return deleted_per_model.get(Comment._meta.label, 0)

def published_feed() -> list[str]:
    """50 newest published posts as "title | email | category". 1 SQL query.

    select_related adds JOINs for author and category to the same query.
    """
    posts = (
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .select_related('author', 'category')
        .order_by('-created_at')[:FEED_LIMIT]
    )
    return [
        FEED_SEPARATOR.join(
            [
                post.title,
                post.author.email,
                post.category.name if post.category else UNCATEGORIZED,
            ]
        )
        for post in posts
    ]


def newest_posts_with_tags() -> list[str]:
    """20 newest posts as "title: tag1, tag2". 2 SQL queries.

    prefetch_related loads the tags of all 20 posts with one extra query.
    """
    posts = (
        Post.objects
        .order_by('-created_at')
        .prefetch_related(Prefetch('tags', queryset=Tag.objects.order_by('name')))
        [:NEWEST_WITH_TAGS_LIMIT]
    )
    return [
        f'{post.title}: {TAGS_SEPARATOR.join(tag.name for tag in post.tags.all())}'
        for post in posts
    ]


def categories_with_published_posts() -> dict[str, list[str]]:
    """{category: [published titles, newest first]}. 2 SQL queries.

    post_set.filter(...) would send a new query for every category,
    so the filter goes inside Prefetch.
    """
    categories = Category.objects.order_by('name').prefetch_related(
        Prefetch(
            'post_set',
            queryset=Post.objects
            .filter(status=Post.Status.PUBLISHED)
            .order_by('-created_at'),
            to_attr='published_posts',
        )
    )
    return {
        category.name: [post.title for post in category.published_posts]
        for category in categories
    }

def posts_with_last_comment() -> QuerySet[Post]:
    """Published posts with last_comment: the body of the newest comment.

    OuterRef('pk') is the id of the current post in the outer query.
    A Subquery must return one column and one row: values() + [:1].
    """
    newest_comment = (
        Comment.objects
        .filter(post=OuterRef('pk'))
        .order_by('-created_at')
        .values('body')[:1]
    )
    return (
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .annotate(last_comment=Subquery(newest_comment))
        .order_by('-created_at')
    )


def posts_with_staff_comments() -> QuerySet[Post]:
    """Posts with at least one comment from a staff user (WHERE EXISTS)."""
    staff_comments = Comment.objects.filter(post=OuterRef('pk'), author__is_staff=True)
    return Post.objects.filter(Exists(staff_comments))


def users_with_draft_as_latest_post() -> QuerySet[User]:
    """Users whose newest post is a draft, with latest_post_status."""
    latest_post_status = (
        Post.objects
        .filter(author=OuterRef('pk'))
        .order_by('-created_at')
        .values('status')[:1]
    )
    return (
        User.objects
        .annotate(latest_post_status=Subquery(latest_post_status))
        .filter(latest_post_status=Post.Status.DRAFT)
    )


QUERIES: dict[int, Callable[..., Any]] = {
    1: categories_by_name,
    2: published_posts,
    3: newest_published_posts,
    4: post_by_slug,
    5: active_users_count,
    6: has_drafts,
    7: published_posts_page,
    8: posts_with_word_in_title,
    9: users_with_email_domain,
    10: posts_without_category,
    11: categories_by_slugs,
    12: posts_in_month,
    13: posts_last_days,
    14: posts_between,
    15: author_published_posts,
    16: posts_with_tag,
    17: comments_in_category,
    18: users_with_published_posts,
    19: posts_without_tags,
    20: users_without_comments,
    21: posts_with_both_tags,
    22: search_posts,
    23: published_posts_missing_info,
    24: edited_posts,
    25: comments_by_post_author,
    26: comments_before_post,
    27: published_authors_emails,
    28: published_posts_overview,
    29: posts_stats,
    30: average_comments_per_post,
    31: categories_with_post_count,
    32: categories_with_published_count,
    33: top_authors,
    34: popular_tags,
    35: posts_per_status,
    36: users_activity,
    37: search_users_by_full_name,
    38: published_posts_per_month,
    39: posts_with_popularity,
    40: get_or_create_tag,
    41: publish_old_drafts,
    42: tag_category_posts,
    43: merge_categories,
    44: delete_inactive_users_comments,
    45: published_feed,
    46: newest_posts_with_tags,
    47: categories_with_published_posts,
    48: posts_with_last_comment,
    49: posts_with_staff_comments,
    50: users_with_draft_as_latest_post,
}
