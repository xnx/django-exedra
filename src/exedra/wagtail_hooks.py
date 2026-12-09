"""The forum in Wagtail's admin, under Forum: its categories (where a class's is made,
with its group) and threads (to pin, lock or move one). Wagtail loads this module
itself; on a site without Wagtail it is never imported. Posts are moderated under
heckle's Comments."""

from wagtail.admin.panels import FieldPanel
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from .models import Category, Thread


class CategoryViewSet(SnippetViewSet):
    model = Category
    icon = "folder-open-inverse"
    list_display = ["name", "slug", "group", "position"]
    search_backend_name = None
    panels = [
        FieldPanel("name"),
        FieldPanel("slug"),
        FieldPanel("description"),
        FieldPanel("group"),
        FieldPanel("position"),
    ]


class ThreadViewSet(SnippetViewSet):
    model = Thread
    icon = "comment"
    list_display = ["title", "category", "post_count", "last_post_at"]
    list_filter = ["category", "pinned", "locked"]
    search_fields = ["title"]
    search_backend_name = None
    ordering = ["-last_post_at"]
    panels = [
        FieldPanel("title"),
        FieldPanel("category"),
        FieldPanel("pinned"),
        FieldPanel("locked"),
    ]


class ForumViewSetGroup(SnippetViewSetGroup):
    items = (CategoryViewSet, ThreadViewSet)
    menu_icon = "group"
    menu_label = "Forum"
    menu_name = "forum"


register_snippet(ForumViewSetGroup)
