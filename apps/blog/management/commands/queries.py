from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.db.models import Count, Model, QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.auths.models import User
from apps.blog.models import Post
from apps.blog.queries import QUERIES

ROWS_TO_SHOW = 5
INDENT = '  '
MAX_LINE_LENGTH = 110
ELLIPSIS = '…'
DATA_CHANGING_QUERIES = range(40, 45)

SAMPLE_PAGE = 2
SAMPLE_DAYS = 30
SAMPLE_PERIOD_START_DAYS_AGO = 60
SAMPLE_MIN_TAG_POSTS = 12
SAMPLE_FULL_NAME_LAST_NAME_PART = 3
MIN_TAGS_FOR_BOTH_TAGS = 2


def _first_post_slug() -> str | None:
    return Post.objects.values_list('slug', flat=True).first()


def _published_author_email() -> str | None:
    """An email from the database: the author of a published post."""
    return (
        Post.objects
        .filter(status=Post.Status.PUBLISHED)
        .values_list('author__email', flat=True)
        .first()
    )


def _partial_full_name() -> str:
    """"john smi" for John Smith: the search must find the full name."""
    user = User.objects.filter(is_superuser=False).first()
    if user is None:
        return ''
    return f'{user.first_name} {user.last_name[:SAMPLE_FULL_NAME_LAST_NAME_PART]}'.lower()


def _two_tags_of_one_post() -> dict[str, str | None]:
    """Two tags that one post really has, so #21 is not empty."""
    post = (
        Post.objects
        .annotate(tag_count=Count('tags'))
        .filter(tag_count__gte=MIN_TAGS_FOR_BOTH_TAGS)
        .first()
    )
    slugs = list(post.tags.values_list('slug', flat=True)) if post else []
    slugs += [None] * MIN_TAGS_FOR_BOTH_TAGS
    return {'first_slug': slugs[0], 'second_slug': slugs[1]}

QUERY_ARGUMENTS: dict[int, dict[str, Any] | Callable[[], dict[str, Any]]] = {
    4: {'slug': _first_post_slug},
    7: {'page': SAMPLE_PAGE},
    8: {'word': 'django'},
    9: {'domain': 'example.com'},
    11: {'slugs': ['python', 'django', 'devops']},
    12: {
        'year': lambda: timezone.now().year,
        'month': lambda: timezone.now().month,
    },
    13: {'days': SAMPLE_DAYS},
    14: {
        'start': lambda: (timezone.now() - timedelta(days=SAMPLE_PERIOD_START_DAYS_AGO)).date(),
        'end': lambda: (timezone.now() - timedelta(days=SAMPLE_DAYS)).date(),
    },
    15: {'email': _published_author_email},
    16: {'tag_slug': 'docker'},
    17: {'category_slug': 'python'},
    21: _two_tags_of_one_post,
    22: {'text': 'django'},
    34: {'min_posts': SAMPLE_MIN_TAG_POSTS},
    37: {'text': _partial_full_name},
    40: {'name': 'Django ORM'},
    41: {'days': SAMPLE_DAYS},
    42: {'category_slug': 'python', 'tag_slug': 'tutorial'},
    43: {'source_slug': 'frontend', 'target_slug': 'testing'},
}


class Command(BaseCommand):
    help = 'Run the ORM queries from apps/blog/queries.py.'

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            '--number', type=int,
            help='Run only this query (40-44 change the data and run only like this)',
        )
        parser.add_argument(
            '--sql', action='store_true',
            help='Also print the SQL that Django sent to the database',
        )

    def handle(self, *args: Any, **options: Any) -> None:
        number: int | None = options['number']
        show_sql: bool = options['sql']

        if number is None:
            numbers = [n for n in QUERIES if n not in DATA_CHANGING_QUERIES]
        elif number in QUERIES:
            numbers = [number]
        else:
            raise CommandError(
                f'Query #{number} does not exist. Choose from {min(QUERIES)} to {max(QUERIES)}.'
            )

        for index, query_number in enumerate(numbers):
            if index:
                self.stdout.write('')
            self.run_query(query_number, show_sql)

    def run_query(self, number: int, show_sql: bool) -> None:
        function = QUERIES[number]
        arguments = self.resolve_arguments(QUERY_ARGUMENTS.get(number, {}))

        with CaptureQueriesContext(connection) as context:
            result = function(**arguments)
            annotations: list[str] = []
            if isinstance(result, QuerySet):
                annotations = list(result.query.annotations)
                result = list(result)

        count = len(context.captured_queries)
        word = 'query' if count == 1 else 'queries'
        self.stdout.write(
            self.style.SUCCESS(f'#{number} {function.__name__} — {count} SQL {word}')
        )
        if show_sql:
            for captured in context.captured_queries:
                self.stdout.write(captured['sql'])
        self.write_result(result, annotations)

    @staticmethod
    def resolve_arguments(
        arguments: dict[str, Any] | Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        if callable(arguments):
            return arguments()
        return {
            name: value() if callable(value) else value
            for name, value in arguments.items()
        }

    def write_result(self, result: Any, annotations: list[str]) -> None:
        if isinstance(result, dict) and any(isinstance(v, list) for v in result.values()):
            rows = [f'{key}: {value}' for key, value in result.items()]
        elif isinstance(result, list):
            rows = [self.format_row(row, annotations) for row in result]
        elif isinstance(result, dict):
            for key, value in result.items():
                self.stdout.write(f'{INDENT}{key}: {value}')
            return
        else:
            self.stdout.write(INDENT + self.shorten(self.format_row(result, annotations)))
            return

        for row in rows[:ROWS_TO_SHOW]:
            self.stdout.write(INDENT + self.shorten(row))
        noun = 'row' if len(rows) == 1 else 'rows'
        self.stdout.write(f'{INDENT}({len(rows)} {noun})')

    @staticmethod
    def format_row(row: Any, annotations: list[str]) -> str:
        if isinstance(row, Model):
            values = {name: getattr(row, name) for name in annotations}
            return f'{row} {values}' if values else str(row)
        return str(row)

    @staticmethod
    def shorten(text: str) -> str:
        if len(text) <= MAX_LINE_LENGTH:
            return text
        return text[:MAX_LINE_LENGTH] + ELLIPSIS
