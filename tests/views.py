from django.shortcuts import get_object_or_404, render

from tests.models import Lesson


def lesson(request, pk):
    return render(request, "lesson.html", {"lesson": get_object_or_404(Lesson, pk=pk)})
