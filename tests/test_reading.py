"""Which threads and posts are new to a reader (reading.py)."""

from datetime import timedelta

from django.utils import timezone
from heckle.models import Comment

from exedra.models import Reader, ReadMark, Thread
from tests.models import Lesson


def post(thread, user=None, ago=timedelta(0), body="A post."):
    comment = Comment.objects.create(
        target=thread,
        name=user.username if user else "someone",
        user=user,
        body=body,
        status="approved",
        created=timezone.now() - ago,
    )
    thread.update_counts()
    return comment


def text(response):
    return response.content.decode()


def test_nothing_from_before_a_member_joined_is_new(client, general, ada):
    old = Thread.objects.create(category=general, title="Old")
    post(old, ago=timedelta(days=3))
    client.force_login(ada)
    listed = text(client.get("/forum/general/"))
    assert ">Old</a>" in listed and "exedra-new" not in listed
    assert "with new posts" not in text(client.get("/forum/"))
    assert "since your last visit" not in text(client.get(old.forum_url()))


def test_new_posts_are_marked_until_they_are_read(client, general, ada, babbage):
    thread = Thread.objects.create(category=general, title="Units")
    first = post(thread, babbage)
    client.force_login(ada)
    assert "1 with new posts" in text(client.get("/forum/"))
    assert '>Units</a> <span class="exedra-tag exedra-new">New</span>' in text(
        client.get("/forum/general/")
    )
    page = text(client.get(thread.forum_url()))
    assert (
        f'1 new post since your last visit: <a href="#comment-{first.pk}">go to it</a>.'
        in page
    )
    assert ReadMark.objects.filter(user=ada, thread=thread).exists()
    assert "exedra-new" not in text(client.get("/forum/general/"))
    assert "with new posts" not in text(client.get("/forum/"))
    assert "since your last visit" not in text(client.get(thread.forum_url()))

    second = post(thread, babbage)
    post(thread, ada)  # a reader's own post is never new to them
    third = post(thread, babbage)
    page = text(client.get(thread.forum_url()))
    assert (
        f'2 new posts since your last visit: <a href="#comment-{second.pk}">'
        "go to the first</a>." in page
    )
    assert third.pk

    client.logout()
    assert "since your last visit" not in text(client.get(thread.forum_url()))


def test_marking_everything_as_read(client, general, ada, babbage):
    thread = Thread.objects.create(category=general, title="Units")
    post(thread, babbage)
    client.force_login(ada)
    client.get(thread.forum_url())
    other = Thread.objects.create(category=general, title="Weights")
    post(other, babbage)
    assert "1 with new posts" in text(client.get("/forum/"))
    response = client.post("/forum/read/")
    assert response.status_code == 302 and response.url == "/forum/"
    assert "with new posts" not in text(client.get("/forum/"))
    assert Reader.objects.get(user=ada).all_read_at is not None
    assert not ReadMark.objects.filter(user=ada).exists()
    post(other, babbage)
    assert "1 with new posts" in text(client.get("/forum/"))
    assert client.get("/forum/read/").status_code == 405


def test_a_subject_s_page_shows_and_reads_its_new_posts(client, general, ada, babbage):
    lesson = Lesson.objects.create(title="Least squares")
    thread = Thread.general_for(lesson)
    post(thread, babbage)
    client.force_login(ada)
    assert "1 new post since your last visit" in text(
        client.get(lesson.get_absolute_url())
    )
    assert "exedra-new" not in text(client.get("/forum/general/"))
