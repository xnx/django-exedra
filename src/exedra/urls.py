from django.urls import path

from . import views

app_name = "exedra"

# A category's slug cannot be one of the paths before it (models.RESERVED_SLUGS).
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.new_thread, name="new_about"),
    path("read/", views.mark_all_read, name="read"),
    path("subscriptions/", views.subscriptions, name="subscriptions"),
    path("subscription/<int:pk>/", views.subscription, name="subscription"),
    path("unsubscribe/<str:token>/", views.unsubscribe, name="unsubscribe"),
    path("<slug:slug>/", views.category, name="category"),
    path("<slug:slug>/new/", views.new_thread, name="new"),
    path("<slug:slug>/<int:pk>-<slug:thread_slug>/", views.thread, name="thread"),
]
