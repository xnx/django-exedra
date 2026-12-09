from django.contrib import admin
from django.urls import include, path

from tests import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comments/", include("heckle.urls")),
    path("forum/", include("exedra.urls")),
    path("lessons/<int:pk>/", views.lesson, name="lesson"),
]
