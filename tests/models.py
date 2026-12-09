from django.db import models
from django.urls import reverse


class Course(models.Model):
    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title


class Lesson(models.Model):
    """Something that threads are about, as a site's lesson is."""

    title = models.CharField(max_length=100)
    course = models.ForeignKey(Course, null=True, on_delete=models.CASCADE)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("lesson", args=[self.pk])


def category_for(subject):
    """EXEDRA_CATEGORY_FOR in the tests that set it: a category for each course."""
    from exedra.models import Category

    course = getattr(subject, "course", None)
    return Category.for_subject(course) if course is not None else None
