"""The app's settings. A site overrides one by setting EXEDRA_<NAME>."""

from django.conf import settings
from django.utils.module_loading import import_string

DEFAULTS = {
    # The dotted path of a function that gives the category for the threads about
    # an object (its subject), or None; DEFAULT_CATEGORY's if empty or None.
    "CATEGORY_FOR": "",
    # The slug of the category for threads about an object that CATEGORY_FOR
    # gives none for.
    "DEFAULT_CATEGORY": "",
    # The site's address, such as "https://example.com", for the links in the
    # emails sent when a post is approved in an admin (with no request to take it
    # from); WAGTAILADMIN_BASE_URL if empty.
    "SITE_URL": "",
    # The address emails are sent from; DEFAULT_FROM_EMAIL if empty.
    "FROM_EMAIL": "",
    "THREADS_PER_PAGE": 25,
}


def setting(name):
    return getattr(settings, f"EXEDRA_{name}", DEFAULTS[name])


def site_url(request=None):
    """The site's address, without a trailing slash, or "" if it is not known."""
    url = setting("SITE_URL") or getattr(settings, "WAGTAILADMIN_BASE_URL", "")
    if not url and request is not None:
        url = request.build_absolute_uri("/")
    return url.rstrip("/")


def category_for(subject):
    """The category for the threads about `subject`, or None."""
    from .models import Category

    path = setting("CATEGORY_FOR")
    category = import_string(path)(subject) if path else None
    if category is None and setting("DEFAULT_CATEGORY"):
        category = Category.objects.filter(slug=setting("DEFAULT_CATEGORY")).first()
    return category


def subject_url(subject, request=None):
    """The path of the page that shows an object: a Wagtail page's, or the object's
    get_absolute_url(); "" if it has neither."""
    if subject is None:
        return ""
    if hasattr(subject, "get_url"):
        return subject.get_url(request) or ""
    if hasattr(subject, "get_absolute_url"):
        return subject.get_absolute_url()
    return ""
