# Changelog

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
