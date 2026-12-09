"""Threads about an object (a subject): its general thread, shown on its page, and
the others."""

from django.core import mail
from heckle.models import Comment

from exedra.models import Category, Thread
from tests.conftest import reply
from tests.models import Course, Lesson


def test_a_lesson_shows_its_general_thread(client, general, ada):
    lesson = Lesson.objects.create(title="Least squares")
    page = client.get(lesson.get_absolute_url()).content.decode()
    thread = Thread.objects.get()
    assert (thread.general, thread.subject, thread.category) == (True, lesson, general)
    assert thread.title == "Least squares"
    assert "No posts yet." in page and "Log in</a> to post." in page
    assert thread.get_absolute_url() == "/lessons/1/"

    client.force_login(ada)
    response = reply(client, lesson.get_absolute_url(), body="Why squares?")
    assert response.url == "/lessons/1/?heckle=pending#comments"
    post = Comment.objects.get()
    post.status = Comment.Status.APPROVED
    post.save()
    page = client.get(lesson.get_absolute_url()).content.decode()
    assert "Why squares?" in page and Thread.objects.count() == 1
    listed = client.get("/forum/general/").content.decode()
    assert 'href="/lessons/1/#comments">Least squares</a>' in listed


def test_a_course_s_lessons_share_its_category(client, ada, settings):
    settings.EXEDRA_CATEGORY_FOR = "tests.models.category_for"
    course = Course.objects.create(title="Data fitting")
    one = Lesson.objects.create(title="One", course=course)
    two = Lesson.objects.create(title="Two", course=course)
    for lesson in (one, two):
        client.get(lesson.get_absolute_url())
    category = Category.objects.get()
    assert (category.name, category.slug, category.subject) == (
        "Data fitting",
        "data-fitting",
        course,
    )
    assert set(category.threads.values_list("title", flat=True)) == {"One", "Two"}


def test_a_lesson_without_a_category_has_no_thread(client, db, settings):
    settings.EXEDRA_DEFAULT_CATEGORY = ""
    lesson = Lesson.objects.create(title="Alone")
    page = client.get(lesson.get_absolute_url()).content.decode()
    assert "Discussion" not in page and not Thread.objects.exists()


def test_a_thread_is_started_about_a_lesson(client, general, ada, babbage):
    lesson = Lesson.objects.create(title="Least squares")
    page = client.get(lesson.get_absolute_url()).content.decode()
    link = (
        page.split('class="new-thread" href="')[1].split('"')[0].replace("&amp;", "&")
    )
    client.force_login(ada)
    form = client.get(link).content.decode()
    assert 'about <a href="/lessons/1/">Least squares</a>' in form
    client.post(link, {"title": "Weights", "body": "What about weights?"})
    thread = Thread.objects.get(title="Weights")
    assert (thread.subject, thread.general, thread.category) == (lesson, False, general)
    assert client.get("/forum/new/?about=forged").status_code == 404

    post = thread.posts().get()
    post.status = Comment.Status.APPROVED
    post.save()
    client.force_login(babbage)
    page = client.get(lesson.get_absolute_url()).content.decode()
    assert f'href="{thread.forum_url()}">Weights</a>' in page
    thread_page = client.get(thread.forum_url()).content.decode()
    assert 'About <a href="/lessons/1/">Least squares</a>' in thread_page
    assert not mail.outbox[1:]  # only the moderators' email
