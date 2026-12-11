"""The forum in Django's admin. (On a Wagtail site, wagtail_hooks.py adds categories
and threads to Wagtail's admin too.) Posts are moderated as heckle's comments."""

from django.contrib import admin

from .models import Category, Reader, Subscription, Thread


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "group", "position"]
    list_editable = ["position"]
    prepopulated_fields = {"slug": ["name"]}
    readonly_fields = ["subject_type", "subject_pk", "created"]


@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "category",
        "post_count",
        "last_post_at",
        "pinned",
        "locked",
    ]
    list_filter = ["category", "pinned", "locked", "general"]
    search_fields = ["title"]
    readonly_fields = [
        "author",
        "subject_type",
        "subject_pk",
        "general",
        "created",
        "post_count",
        "last_post_at",
    ]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "thread", "created"]
    search_fields = ["user__username", "thread__title"]
    raw_id_fields = ["user", "thread"]


@admin.register(Reader)
class ReaderAdmin(admin.ModelAdmin):
    list_display = ["user", "emails", "subscribe_when_posting", "all_read_at"]
    search_fields = ["user__username"]
    raw_id_fields = ["user"]
