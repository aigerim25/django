# Blog API

> A blog REST API built with Django and Django REST framework: custom user model, blog models,
> seed command, 50 ORM queries, JWT authentication, Redis cache and Celery tasks.

## Rules throughout the project
- **PEP 8** — use a linter (`ruff` or `flake8`).
- **Constants** — no magic strings or numbers in code. Use constants.
- **Imports** — standard library + third party first, then django rest framework, then django, then local.
- **Naming** — `snake_case` for variables/functions, `PascalCase` for classes, `UPPER_CASE` for constants.
- **Type hints** — annotate function arguments and return types, e.g. `def get_posts_by_author(author_id: int) -> QuerySet[Post]`, `def create_user(email: str, password: str) -> User`.

## Project Structure

```
blog-api/
├── manage.py
├── .gitignore
├── README.md
├── ruff.toml
├── requirements/
│   ├── base.txt
│   ├── dev.txt
│   └── prod.txt
├── docs/
│   ├── erd.png                          # ERD diagram
│   └── blog-api.postman_collection.json # Postman collection with all endpoints
├── logs/
├── apps/
│   ├── common/        # mixins for ViewSets: find or 404, validate or 400
│   ├── auths/         # custom user, JWT: register, login, me, token refresh
│   └── blog/          # categories, tags, posts, comments, queries, Celery task
└── settings/
    ├── .env
    ├── conf.py
    ├── base.py
    ├── celery.py      # the Celery app
    ├── environment.py # picks settings.env.local / prod from BLOG_ENV_ID
    ├── urls.py
    ├── wsgi.py
    ├── asgi.py
    └── env/
        ├── local.py
        └── prod.py
```

## Setup

```
python -m venv venv
venv\Scripts\activate                     # macOS / Linux: source venv/bin/activate
pip install -r requirements/dev.txt
copy settings\.env.example settings\.env  # then put your own secret key there
python manage.py migrate
python manage.py seed
python manage.py createsuperuser
python manage.py runserver
```

Admin: http://127.0.0.1:8000/admin/

## Models

**User** (`apps.auths`):
- `email` — `EmailField(unique=True)`, primary login field
- `first_name` — `CharField(max_length=50)`, required
- `last_name` — `CharField(max_length=50)`, required
- `is_active` — `BooleanField`, default `True`
- `is_staff` — `BooleanField`, default `False`

**Category:**
- `name` — `CharField(max_length=100)`, unique
- `slug` — `SlugField(unique=True)`, URL-friendly identifier

**Tag:**
- `name` — `CharField(max_length=50)`, unique
- `slug` — `SlugField(unique=True)`

**Post:**
- `author` — `ForeignKey(User)`, `on_delete=CASCADE`
- `title` — `CharField(max_length=200)`
- `slug` — `SlugField(unique=True)`
- `body` — `TextField`
- `category` — `ForeignKey(Category)`, `on_delete=SET_NULL`, null allowed
- `tags` — `ManyToManyField(Tag)`, blank allowed
- `status` — `CharField`, use `TextChoices`: `draft`, `published`
- `created_at` — `DateTimeField`, auto-set on creation
- `updated_at` — `DateTimeField`, auto-set on save

**Comment:**
- `post` — `ForeignKey(Post)`, `on_delete=CASCADE`
- `author` — `ForeignKey(User)`, `on_delete=CASCADE`
- `body` — `TextField`
- `created_at` — `DateTimeField`, auto-set on creation

![erd](docs/erd.png)

## Seeding

`python manage.py seed` fills all models with fake data (Faker): users, categories, tags, posts and comments.
Use `python manage.py seed --clear` to delete the old data first (superusers are kept).

- All seeded users have the password `seedpass123`.
- Posts get a random `created_at` in the last 365 days. About 30% of posts have
  `updated_at` 1–30 days later (never later than now), the others have `updated_at = created_at`.
- Every comment gets a random `created_at` between its post's `created_at` and now.
- Users, posts and comments are created with `bulk_create`, the dates are set with one
  `bulk_update` (because `auto_now_add` / `auto_now` overwrite them in `bulk_create`).
  Running `seed` twice does not crash.

## Queries

`apps/blog/queries.py` has 50 ORM queries (one function each, from easy to hard).
`python manage.py queries` runs them and shows the result and the number of SQL queries.

| Run                                         | What it does                                          |
|---------------------------------------------|-------------------------------------------------------|
| `python manage.py queries`                  | Runs all queries except 40–44 (they change the data)  |
| `python manage.py queries --number 31`      | Runs only query 31. Works for 40–44 too               |
| `python manage.py queries --number 6 --sql` | Also prints the SQL that Django sent to the database  |

For a list or a QuerySet the command prints the first 5 rows and the total number of rows.
Values added with `annotate` are printed next to every object.
Sample arguments for queries that need them are in `QUERY_ARGUMENTS` in
`apps/blog/management/commands/queries.py`.

After 40–44 run `python manage.py seed --clear` to get fresh data.

Example:

```
$ python manage.py queries --number 31
#31 categories_with_post_count — 1 SQL query
  Category object (35) {'post_count': 15}
  Category object (36) {'post_count': 14}
  Category object (38) {'post_count': 14}
  Category object (40) {'post_count': 13}
  Category object (39) {'post_count': 12}
  (8 rows)

$ python manage.py queries --number 26 --sql
#26 comments_before_post — 1 SQL query
SELECT "blog_comment"."id", "blog_comment"."post_id", "blog_comment"."author_id", "blog_comment"."body", "blog_comment"."created_at" FROM "blog_comment" INNER JOIN "blog_post" ON ("blog_comment"."post_id" = "blog_post"."id") WHERE "blog_comment"."created_at" < ("blog_post"."created_at")
  (0 rows)

$ python manage.py queries --number 46
#46 newest_posts_with_tags — 2 SQL queries
  Server simple form: async, redis
  Signal database async modern mistakes signal: celery, docker, redis
  Database secure model model: javascript
  Middleware api mistakes docker: react, rest-api, tips
  (20 rows)
```

## API

All URLs start with `/api/auths/v1/` or `/api/blog/v1/` and have no `/` at the end.
By default every endpoint needs a token (`IsAuthenticated`). Endpoints for everyone open themselves.

| Method   | URL                                  | Who                 | What it does |
|----------|--------------------------------------|---------------------|--------------|
| `POST`   | `/api/auths/v1/users/register`       | everyone            | Creates a user: `email`, `password`, `first_name`, `last_name` |
| `POST`   | `/api/auths/v1/users/login`          | everyone            | Email + password → user in the body, tokens in the headers |
| `POST`   | `/api/auths/v1/token/refresh`        | everyone            | `{"refresh": "..."}` → new access token in the header |
| `GET`    | `/api/auths/v1/users/me`             | logged in           | Your profile |
| `PATCH`  | `/api/auths/v1/users/me`             | logged in           | Changes `first_name` and `last_name` |
| `GET`    | `/api/blog/v1/categories`            | everyone            | All categories, A → Z (cached in Redis for 10 minutes) |
| `GET`    | `/api/blog/v1/tags`                  | everyone            | All tags, A → Z (cached in Redis for 10 minutes) |
| `GET`    | `/api/blog/v1/posts`                 | everyone            | Published posts, newest first, 10 per page. `?page=2`, `?category=<slug>` |
| `POST`   | `/api/blog/v1/posts`                 | logged in           | Creates a post. The author is the current user, the slug is made from the title |
| `GET`    | `/api/blog/v1/posts/<id>`            | everyone            | One post. A draft: only for its author (others get `404`) |
| `PATCH`  | `/api/blog/v1/posts/<id>`            | the author          | Changes the post |
| `DELETE` | `/api/blog/v1/posts/<id>`            | the author or staff | Deletes the post |
| `GET`    | `/api/blog/v1/posts/<id>/comments`   | everyone            | Comments of a published post, oldest first |
| `POST`   | `/api/blog/v1/posts/<id>/comments`   | logged in           | Adds a comment (`body`). The author of the post gets an email |

Status codes: `200` read or changed, `201` created, `204` deleted, `400` wrong data,
`401` no token or a bad/old token, `403` logged in but not allowed, `404` not found.

### How to get a token

1. `POST /api/auths/v1/users/login` with `{"email": "...", "password": "..."}`.
   Seeded users have the password `seedpass123`.
2. The tokens are in the **response headers**: `X-Access-Token` (lives 15 minutes)
   and `X-Refresh-Token` (lives 1 day). The body has only the user's data.
3. Send the access token in every request: `Authorization: Bearer <access token>`.
4. When it is old (`401`), `POST /api/auths/v1/token/refresh` with `{"refresh": "<refresh token>"}`:
   the new access token comes in the `X-Access-Token` header.

The Postman collection with all endpoints is in `docs/blog-api.postman_collection.json`.
Its `login` request saves both tokens into collection variables, so other requests just work.

## Redis and Celery

Redis is the cache (categories and tags) and the queue for Celery. Start it first:

| Your system         | How |
|---------------------|-----|
| Docker (any system) | `docker run -d --name blog-redis -p 6379:6379 redis:7` |
| macOS               | `brew install redis`, then `brew services start redis` |
| Windows             | Docker, or Redis inside WSL |

Check: `redis-cli ping` (with Docker: `docker exec -it blog-redis redis-cli ping`) answers `PONG`.
Add `BLOG_REDIS_URL=redis://localhost:6379/0` to `settings/.env`.

Run the project (two terminals):

```
python manage.py migrate
python manage.py seed
python manage.py runserver
celery -A settings worker --loglevel=info     # second terminal; on Windows add --pool=solo
```

When someone comments on a post, the view saves the comment and calls
`send_new_comment_email.delay(comment.id)`. The worker sends the email to the author of the post.
Emails are only printed to the **worker** terminal (console email backend), nothing is really sent.
A comment on your own post sends no email.

Useful Redis commands: `redis-cli KEYS "*"`, `redis-cli TTL ":1:categories"`, `redis-cli DEL ":1:categories"`.
