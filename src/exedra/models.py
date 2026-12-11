"""The forum: categories of threads, threads (whose posts are django-heckle's
comments), readers' subscriptions to threads, and the notices sent for each post."""

from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Max, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from heckle.models import Comment

from . import conf

# The forum's own paths (urls.py), which no category's slug may be.
RESERVED_SLUGS = {"new", "read", "subscription", "subscriptions", "unsubscribe"}


def _subject_filter(obj, prefix="subject"):
    return {
        f"{prefix}_type": ContentType.objects.get_for_model(obj),
        f"{prefix}_pk": str(obj.pk),
    }


class CategoryQuerySet(models.QuerySet):
    def visible_to(self, user):
        """The categories that `user` (or an anonymous visitor) may read: those
        without a group, and those of the user's groups; staff read them all."""
        if user is not None and user.is_authenticated:
            if user.is_staff:
                return self
            return self.filter(Q(group__isnull=True) | Q(group__in=user.groups.all()))
        return self.filter(group__isnull=True)


class Category(models.Model):
    """A category of threads, which anyone may read, or only the members of its
    group (a class, say). One may be for a subject, such as a course, whose pages'
    threads it holds."""

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True, help_text="A sentence or two.")
    group = models.ForeignKey(
        Group,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="exedra_categories",
        help_text="If set, only this group's members (and staff) see the category.",
    )
    subject_type = models.ForeignKey(
        ContentType, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    subject_pk = models.CharField(max_length=64, blank=True)
    subject = GenericForeignKey("subject_type", "subject_pk")
    position = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(default=timezone.now)

    objects = CategoryQuerySet.as_manager()

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                fields=["subject_type", "subject_pk"],
                condition=Q(subject_type__isnull=False),
                name="exedra_one_category_per_subject",
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("exedra:category", args=[self.slug])

    def clean(self):
        if self.slug in RESERVED_SLUGS:
            raise ValidationError(
                {"slug": f"“{self.slug}” is one of the forum's own paths."}
            )

    def is_visible_to(self, user):
        return Category.objects.visible_to(user).filter(pk=self.pk).exists()

    @classmethod
    def for_subject(cls, subject, name=None):
        """The category for `subject`, made (named after it) if it has none."""
        found = cls.objects.filter(**_subject_filter(subject)).first()
        if found is not None:
            return found
        name = (name or str(subject))[:100]
        base = slugify(name)[:90] or "category"
        slug, n = base, 1
        while slug in RESERVED_SLUGS or cls.objects.filter(slug=slug).exists():
            n += 1
            slug = f"{base}-{n}"
        position = (cls.objects.aggregate(Max("position"))["position__max"] or 0) + 1
        return cls.objects.create(
            name=name, slug=slug, subject=subject, position=position
        )


class ThreadQuerySet(models.QuerySet):
    def visible_to(self, user):
        return self.filter(category__in=Category.objects.visible_to(user))

    def listed(self):
        """Threads with at least one approved post."""
        return self.filter(post_count__gt=0)

    def about(self, subject):
        return self.filter(**_subject_filter(subject))


class Thread(models.Model):
    """A thread of posts in a category, perhaps about a subject (any object, such
    as a lesson). A subject's *general* thread is its own discussion, shown on its
    page. The posts are heckle's comments on the thread, which only logged-in users
    may write, with flat replies and quoting."""

    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name="threads"
    )
    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=150, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="exedra_threads",
    )
    subject_type = models.ForeignKey(
        ContentType, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    subject_pk = models.CharField(max_length=64, blank=True)
    subject = GenericForeignKey("subject_type", "subject_pk")
    general = models.BooleanField(
        default=False, help_text="Its subject's own discussion, shown on its page."
    )
    pinned = models.BooleanField(default=False, help_text="Listed first.")
    locked = models.BooleanField(default=False, help_text="Takes no more posts.")
    created = models.DateTimeField(default=timezone.now)
    # Of its approved posts, kept up to date as they are posted and moderated.
    post_count = models.PositiveIntegerField(default=0, editable=False)
    last_post_at = models.DateTimeField(null=True, blank=True, editable=False)

    objects = ThreadQuerySet.as_manager()

    # What heckle asks of the objects it takes comments on.
    comments_need_login = True
    comments_max_depth = 0

    class Meta:
        ordering = ["-pinned", "-last_post_at", "-created"]
        indexes = [models.Index(fields=["subject_type", "subject_pk"])]
        constraints = [
            models.UniqueConstraint(
                fields=["subject_type", "subject_pk"],
                condition=Q(general=True),
                name="exedra_one_general_thread_per_subject",
            )
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:150] or "thread"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        """Where the thread is read: its subject's page for a general thread (so
        that heckle comes back there after a post), else its page in the forum."""
        if self.general:
            url = conf.subject_url(self.subject)
            if url:
                return url
        return self.forum_url()

    @property
    def comments_open(self):
        return not self.locked

    def forum_url(self):
        return reverse("exedra:thread", args=[self.category.slug, self.pk, self.slug])

    @property
    def url(self):
        """The link to the thread from a list: to the posts on its subject's page,
        for a general thread."""
        url = self.get_absolute_url()
        return url + "#comments" if url != self.forum_url() else url

    def posts(self):
        return Comment.objects.for_object(self)

    def update_counts(self):
        approved = self.posts().approved()
        self.post_count = approved.count()
        self.last_post_at = approved.aggregate(Max("created"))["created__max"]
        Thread.objects.filter(pk=self.pk).update(
            post_count=self.post_count, last_post_at=self.last_post_at
        )

    def is_visible_to(self, user):
        return self.category.is_visible_to(user)

    @classmethod
    def general_for(cls, subject):
        """The subject's general thread, made if it has none; None if the subject
        has no category (EXEDRA_CATEGORY_FOR and EXEDRA_DEFAULT_CATEGORY)."""
        found = cls.objects.about(subject).filter(general=True).first()
        if found is not None:
            return found
        category = conf.category_for(subject)
        if category is None:
            return None
        thread, _ = cls.objects.get_or_create(
            general=True,
            **_subject_filter(subject),
            defaults={"category": category, "title": str(subject)[:150]},
        )
        return thread


class Subscription(models.Model):
    """A user is emailed about each post approved in the thread: made when they
    post in it, ended by a button on the thread or the link in each email."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exedra_subscriptions",
    )
    thread = models.ForeignKey(
        Thread, on_delete=models.CASCADE, related_name="subscriptions"
    )
    created = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "thread"], name="exedra_one_subscription"
            )
        ]

    def __str__(self):
        return f"{self.user} → {self.thread}"


class Notice(models.Model):
    """That the subscribers have been emailed about a post, which is done once,
    however often its status changes."""

    post = models.OneToOneField(Comment, on_delete=models.CASCADE, related_name="+")
    sent = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Notice of {self.post_id}"


class Reader(models.Model):
    """A user's settings in the forum, and when they last marked everything as read.
    A user without one has the defaults."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exedra_reader"
    )
    emails = models.BooleanField(
        default=True,
        help_text="Emailed about new posts in the threads they are subscribed to.",
    )
    subscribe_when_posting = models.BooleanField(
        default=True, help_text="Subscribed to each thread they post in."
    )
    all_read_at = models.DateTimeField(null=True, blank=True, editable=False)

    def __str__(self):
        return str(self.user)

    @classmethod
    def of(cls, user):
        """The user's settings, made with the defaults if they have none."""
        reader, _ = cls.objects.get_or_create(user=user)
        return reader


class ReadMark(models.Model):
    """When a user last read a thread, after which its posts are new to them."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exedra_read_marks",
    )
    thread = models.ForeignKey(
        Thread, on_delete=models.CASCADE, related_name="read_marks"
    )
    read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "thread"], name="exedra_one_read_mark"
            )
        ]

    def __str__(self):
        return f"{self.user} read {self.thread}"
