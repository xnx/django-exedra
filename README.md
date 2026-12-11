# django-exedra

The django-exedra package adds a forum to a Django site, for discussion among the people who take part in its learning material: categories of threads, which anyone may read or only the members of one group (a class, say); threads that may be about any object of the site, such as a lesson, whose own *general* thread is shown on its page; flat replies with quoting; and email to each thread's participants when something new is posted. Posting needs an account.

The posts are comments of [django-heckle](https://github.com/xnx/django-heckle), so that they are written in the same cleaned Markdown, moderated in the same queue (with the same emails to the moderators) and drawn with the same pictures of their authors as the site's other comments. The name comes from the *exedra* of Greek and Roman architecture: a semicircular recess with seats, open to a colonnade, in which philosophers met to talk.

The package needs Python 3.12 or later, Django 5.2 or later and django-heckle 0.2 to 0.4, and works with or without Wagtail. With django-heckle 0.3 and `HECKLE_MATHS`, maths in posts is kept for the site to typeset; with 0.4, members can report posts to the moderators, and posts can carry badges (`HECKLE_BADGES`). It runs on https://scipython.com.

## Installation

```bash
pip install django-exedra            # or "django-exedra[wagtail]"
```

Add both apps to `INSTALLED_APPS`, include both sets of URLs and migrate:

```python
INSTALLED_APPS = [
    ...,
    "heckle",
    "exedra",
]
```

```python
urlpatterns = [
    ...,
    path("comments/", include("heckle.urls")),
    path("forum/", include("exedra.urls")),
]
```

The site must be able to send email, and must have a login page (`LOGIN_URL`), since only logged-in users post. django-heckle's own installation notes apply too.

## Categories and threads

Categories are made in Django's admin or, on a Wagtail site, in Wagtail's admin under *Forum*. A category with a *group* is seen only by that group's members and by staff, in its listing, its threads and its emails. The forum's index (`/forum/`) lists the categories that the visitor may read, each category's page lists its threads (pinned ones first, then by their latest post), and a logged-in user starts a thread from a category's page, with a title and a first post.

A thread is listed once it has an approved post. Until then, its page is seen only by its author and by staff. A thread can be pinned (listed first) or locked (no more posts) in either admin.

## Threads about an object

A thread can be about any object, its *subject*. Each subject can also have one *general* thread, its own discussion, which its page shows in place of comments. The forum lists the general thread with a link to that page, and posting in it comes back there. A page shows a subject's threads with three template tags:

```django
{% load exedra_tags heckle_tags %}
{% exedra_general_thread lesson as thread %}
{% if thread %}
  <h2>Discussion</h2>
  {% heckle_comments thread template="exedra/posts.html" %}
{% endif %}
{% exedra_threads lesson as threads %}
{% if threads %}{% include "exedra/_threads.html" %}{% endif %}
<a href="{% exedra_new_thread_url lesson %}">Start a thread about this lesson</a>
```

`exedra_general_thread` makes the general thread the first time it is asked for, in the category that `EXEDRA_CATEGORY_FOR` gives for the subject, else in the category `EXEDRA_DEFAULT_CATEGORY`; with neither, the subject has no general thread. `exedra_threads` gives the subject's other threads that the visitor may read, and `exedra_new_thread_url` the address of the form for a new thread about it, which names the subject in a signed token. The subject's page is that of a Wagtail page, or else the object's `get_absolute_url()`.

`EXEDRA_CATEGORY_FOR` is the dotted path of a function that takes the subject and returns a category, or `None`. `Category.for_subject(obj)` returns the category for an object, made and named after it the first time, so that a function such as

```python
def category_for(lesson):
    return Category.for_subject(lesson.course)
```

gives each course a category of its own, which holds the threads about its lessons.

## Posts, moderation and quoting

A thread is an object that heckle takes comments on only from logged-in users (`comments_need_login`), with flat replies (`comments_max_depth = 0`): each post can be quoted, which begins a new post with its text as a Markdown quotation. Each post waits for a moderator's approval, as heckle's comments do, unless its author is staff or is trusted after `HECKLE_TRUST_AFTER` approved posts (with `HECKLE_TRUST_AFTER = 1`, only a new member's first post waits). Posts are moderated from the link in the moderators' email, or in the admin under heckle's comments.

## Notifications

A user who posts in a thread is subscribed to it, and is emailed about each post approved in it after that, with a link to the post. A button on the thread's page subscribes a user or stops the emails. The page *Your subscriptions* (`/forum/subscriptions/`, linked from the forum's index and from each email) lists the threads a user is subscribed to, each with a button to stop, and one to stop them all; and it switches off all the emails at once, or subscribing to each thread the user posts in. Each email carries a signed link to unsubscribe, which also goes in its `List-Unsubscribe` header, so that a mail client can offer it as one click. The link opens a page with a button, rather than unsubscribing at once, so that a mail scanner that follows links unsubscribes nobody. Nobody is emailed about their own post, nor about a thread in a category that they can no longer read, and each post is announced once, however often its status changes.

The emails are sent while the post is approved (in the request), one to each subscriber. Their links need the site's address: `EXEDRA_SITE_URL`, else Wagtail's `WAGTAILADMIN_BASE_URL`. Without either, a post approved in an admin is announced to nobody, and a warning is logged.

## Unread posts

The forum shows each logged-in user what is new to them: the posts approved in a thread since they last read it, which is whenever a page shows them its posts (the thread's own page, or its subject's). A category's list marks each thread with new posts *New*, the forum's index counts them in each category, and a thread's posts begin with a notice of how many are new, with a link to the first. A user's own posts are never new to them. Nothing posted before a user joined the site counts as new, so that a new member does not find the whole forum unread, and *Mark all as read* on the index makes everything up to then read. Each post is drawn by `heckle/_comment.html` with `new` true if it is new to the reader, which a site's copy of that template can show.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `EXEDRA_CATEGORY_FOR` | `""` | The dotted path of a function that gives the category for the threads about a subject, or `None` |
| `EXEDRA_DEFAULT_CATEGORY` | `""` | The slug of the category for threads about a subject that `EXEDRA_CATEGORY_FOR` gives none for |
| `EXEDRA_SITE_URL` | `""` | The site's address (`"https://example.com"`), for the links in emails; `WAGTAILADMIN_BASE_URL` if empty |
| `EXEDRA_FROM_EMAIL` | `""` | The address emails are sent from; `DEFAULT_FROM_EMAIL` if empty |
| `EXEDRA_THREADS_PER_PAGE` | `25` | The threads on each page of a category |

A category's slug cannot be `new`, `read`, `subscription`, `subscriptions` or `unsubscribe`, which are paths of the forum's own.

## Templates and styles

The forum's pages extend `exedra/page.html`, which by default is a page of its own. A site overrides it to put them inside its own pages:

```django
{% extends "base.html" %}
{% block title %}{% block exedra_title %}{% endblock %}{% endblock %}
{% block content %}{% block exedra_content %}{% endblock %}{% endblock %}
```

The pages are `exedra/index.html`, `category.html`, `thread.html`, `new_thread.html`, `subscriptions.html` and `unsubscribe.html`; a list of threads is `exedra/_threads.html`, the button for a thread's emails `exedra/_subscription.html`, a thread's posts `exedra/posts.html` (with heckle's context, and no heading, which the page gives) and the form for a post `exedra/_form.html`. The email is `exedra/email/notice.txt`. Any of these can be overridden.

The posts are drawn with heckle's stylesheet. The forum's own has no dependence on a CSS framework, and its colours follow the page's text colour and `color-scheme`, unless the site sets these custom properties on `.exedra`: `--exedra-ink`, `--exedra-muted`, `--exedra-line`, `--exedra-accent` and `--exedra-accent-on`.

## Development

```bash
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Licence

BSD 3-Clause; see `LICENSE`.
