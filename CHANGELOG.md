# Changelog

## 0.2.1 (11 December 2026)

- Works with django-heckle 0.4 too: a post's page shows heckle's form for reporting it, and the notices after a report.

## 0.2.0 (11 December 2026)

- Unread posts: threads with posts new to a logged-in user are marked *New* in their category and counted on the index, and a thread's new posts are announced, with a link to the first, until the user has read them (new models `Reader` and `ReadMark`; migrate). Nothing from before a user joined counts as new; *Mark all as read* on the index.
- *Your subscriptions* (`/forum/subscriptions/`): the threads a user is subscribed to, with buttons to stop one or all, and settings to stop all the emails or not to be subscribed to the threads they post in. Each email links to it.
- `read` and `subscriptions` are no longer allowed as a category's slug.

## 0.1.1 (11 December 2026)

- Works with django-heckle 0.3 as well as 0.2 (which 0.1.0 required), so that posts can contain maths (`HECKLE_MATHS`).

## 0.1.0 (9 December 2026)

The first release.

- Categories of threads, each seen by everyone or only by the members of one group (and staff).
- Threads, started by logged-in users with a title and a first post, listed once a post is approved; pinned and locked threads.
- Threads about any object (a subject), including the subject's own general thread, shown on its page, and a category for each subject's threads (`EXEDRA_CATEGORY_FOR`, `EXEDRA_DEFAULT_CATEGORY`, `Category.for_subject`).
- Posts that are django-heckle's comments: Markdown, moderation by email and in the admin, trusted members, flat replies and quoting.
- Email to a thread's subscribers (its posters, and those who ask) when a post is approved, with a signed link to unsubscribe and a one-click `List-Unsubscribe` header.
- The forum in Django's admin and, under *Forum*, in Wagtail's.
