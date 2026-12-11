"""Which threads and posts are new to a logged-in user: approved posts made since they
last read the thread (a ReadMark, set whenever a page shows them its posts), or
else since they last marked everything as read, or joined the site, so that a new
member does not find the whole forum new. Their own posts are never new to them."""

from django.utils import timezone

from .models import Reader, ReadMark


def _user(user):
    return user if user is not None and user.is_authenticated else None


def floor(user):
    """The time before which nothing is new to the user."""
    reader = Reader.objects.filter(user=user).first()
    times = [user.date_joined, reader.all_read_at if reader else None]
    return max(t for t in times if t is not None)


def mark_new(threads, user):
    """Set `is_new` on each thread: whether it has a post that is new to the user."""
    threads = list(threads)
    user = _user(user)
    if user is None:
        for thread in threads:
            thread.is_new = False
        return threads
    marks = dict(
        ReadMark.objects.filter(user=user, thread__in=threads).values_list(
            "thread_id", "read_at"
        )
    )
    since = floor(user)
    for thread in threads:
        read = max(marks.get(thread.pk) or since, since)
        thread.is_new = thread.last_post_at is not None and thread.last_post_at > read
    return threads


def read(user, thread, posts):
    """The posts (of `posts`, the thread's approved ones) that are new to the user,
    who has now read the thread; nothing for a visitor who is not logged in."""
    user = _user(user)
    if user is None or thread is None:
        return []
    mark = ReadMark.objects.filter(user=user, thread=thread).first()
    since = max(mark.read_at if mark else floor(user), floor(user))
    new = [p for p in posts if p.created > since and p.user_id != user.pk]
    ReadMark.objects.update_or_create(
        user=user, thread=thread, defaults={"read_at": timezone.now()}
    )
    return new


def mark_all_read(user):
    reader = Reader.of(user)
    reader.all_read_at = timezone.now()
    reader.save(update_fields=["all_read_at"])
    ReadMark.objects.filter(user=user).delete()  # all older than that now


def new_by_category(user, categories):
    """{category id: the number of its threads with posts new to the user}."""
    from django.db.models import Count, F, OuterRef, Q, Subquery

    from .models import Thread

    user = _user(user)
    if user is None:
        return {}
    marks = ReadMark.objects.filter(user=user, thread=OuterRef("pk")).values("read_at")
    rows = (
        Thread.objects.listed()
        .filter(category__in=categories, last_post_at__gt=floor(user))
        .annotate(read_at=Subquery(marks[:1]))
        .filter(Q(read_at__isnull=True) | Q(read_at__lt=F("last_post_at")))
        .values("category")
        .annotate(count=Count("pk"))
    )
    return {row["category"]: row["count"] for row in rows}
