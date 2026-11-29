# Blog-api (HW1,HW3)

> A blog REST API bulit with Django and Django REST framework. Create custom user and blog models 

## Rules throughout the project:
- **PEP 8** — use a linter (`ruff` or `flake8`).
- **Constants** — no magic strings or numbers in code. Use constants.
- **Imports** — standard library + third party first, then django rest framework, then django, then local.
- **Naming** — `snake_case` for variables/functions, `PascalCase` for classes, `UPPER_CASE` for constants.
- **Type hints** — annotate function arguments and return types, e.g. `def get_posts_by_author(author_id: int) -> QuerySet[Post]`, `def create_user(email: str, password: str) -> User`.


## Project Structure
blog-api/
├── manage.py
├── .gitignore
├── README.md
├── requirements/
│   ├── base.txt      
│   ├── dev.txt         
│   └── prod.txt     
├── docs/
│   └── erd.png       # there we have erd diagram 
├── logs/              
├── apps/
│   ├── auths/          
│   └── blog/           
└── settings/
    ├── .env           
    ├── conf.py     
    ├── base.py         
    ├── urls.py
    ├── wsgi.py
    ├── asgi.py
    └── env/
        ├── local.py    
        └── prod.py    

## auths app contained from: 
- `email` — `EmailField(unique=True)`, primary login field
- `first_name` — `CharField(max_length=50)`, required
- `last_name` — `CharField(max_length=50)`, required
- `is_active` — `BooleanField`, default `True`
- `is_staff` — `BooleanField`, default `False`

## blog app contained from: 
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

**Seeding:**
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
```

## What we learned from this practice:
- How to build models, how to write them from the scratch 
- How the project structure should be been (clear and understandable dir locations)
- How to build ERD diagram for better visualizing our project

![erd](docs/erd.png)