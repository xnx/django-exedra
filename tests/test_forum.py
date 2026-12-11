"""Categories, threads and posts."""

import pytest
from django.core import mail
from heckle import models as heckle_models
from heckle.models import Comment

from exedra.models import Category, Subscription, Thread
from tests.conftest import make_user, reply


def start(client, category, title="Fitting a line", body="How do I fit $y = mx$?"):
    return client.post(f"/forum/{category.slug}/new/", {"title": title, "body": body})


def approve(post):
    post.status = Comment.Status.APPROVED
    post.save()


def test_categories_are_seen_by_their_groups(client, general, tutors, ada):
    page = client.get("/forum/").content.decode()
    assert "General" in page and "Tutors" not in page
    assert client.get("/forum/tutors/").status_code == 404

    client.force_login(ada)
    assert client.get("/forum/tutors/").status_code == 404
    ada.groups.add(tutors.group)
    page = client.get("/forum/").content.decode()
    assert "Tutors&#x27; room" in page and "Tutors only" in page
    assert client.get("/forum/tutors/").status_code == 200

    staff = make_user("staff", is_staff=True)
    client.force_login(staff)
    assert client.get("/forum/tutors/").status_code == 200


def test_a_member_starts_a_thread_whose_first_post_waits(client, general, ada, babbage):
    response = client.get("/forum/general/new/")
    assert response.status_code == 302 and "/accounts/login/" in response.url

    client.force_login(ada)
    assert "Start the thread" in client.get("/forum/general/new/").content.decode()
    response = start(client, general, title="  Fitting   a line ")
    thread = Thread.objects.get()
    assert thread.title == "Fitting a line" and thread.slug == "fitting-a-line"
    assert thread.author == ada and thread.category == general
    assert (
        response.url
        == f"/forum/general/{thread.pk}-fitting-a-line/?heckle=pending#comments"
    )
    (post,) = thread.posts()
    assert (post.status, post.name, post.user) == ("pending", "ada", ada)
    assert mail.outbox[0].subject == "Comment awaiting approval: Fitting a line"
    assert Subscription.objects.filter(user=ada, thread=thread).exists()

    page = client.get(response.url).content.decode()
    assert "will appear once it has been approved" in page
    assert "Fitting a line" not in client.get("/forum/general/").content.decode()
    client.force_login(babbage)
    assert client.get(thread.forum_url()).status_code == 404  # nothing approved

    approve(post)
    thread.refresh_from_db()
    assert thread.post_count == 1 and thread.last_post_at == post.created
    page = client.get("/forum/general/").content.decode()
    assert f'href="{thread.forum_url()}">Fitting a line</a>' in page
    assert "1 post" in page
    assert "1 thread" in client.get("/forum/").content.decode()


def test_staff_and_trusted_members_threads_appear_at_once(
    client, general, ada, settings
):
    settings.HECKLE_TRUST_AFTER = 1
    client.force_login(ada)
    start(client, general, title="First")
    approve(Comment.objects.get())
    response = start(client, general, title="Second")
    second = Thread.objects.get(title="Second")
    post = second.posts().get()
    assert post.status == "approved"
    assert response.url == f"{second.forum_url()}?heckle=approved#comment-{post.pk}"

    client.force_login(make_user("christian", is_staff=True))
    start(client, general, title="From staff")
    assert Thread.objects.get(title="From staff").posts().get().by_staff


def test_replies_are_flat_and_posts_are_quoted(client, general, ada, babbage):
    thread = Thread.objects.create(category=general, title="Units")
    first = Comment.objects.create(
        target=thread, name="ada", body="In SI units.", status="approved", user=ada
    )
    thread.update_counts()
    page = client.get(thread.forum_url()).content.decode()
    assert "In SI units." in page and "Log in</a> to post." in page

    client.force_login(babbage)
    page = client.get(thread.forum_url()).content.decode()
    assert "Posting as babbage." in page and "?reply=" not in page
    page = client.get(thread.forum_url() + f"?quote={first.pk}").content.decode()
    assert "Quote ada" in page and "&gt; **ada** wrote:" in page
    response = reply(
        client, thread.forum_url(), body="> **ada** wrote:\n>\n> In SI.\n\nAgreed."
    )
    assert response.url == f"{thread.forum_url()}?heckle=pending#comments"
    assert Subscription.objects.filter(user=babbage, thread=thread).exists()


def test_a_locked_thread_takes_no_posts(client, general, ada):
    thread = Thread.objects.create(category=general, title="Closed", locked=True)
    Comment.objects.create(target=thread, name="ada", body="Old.", status="approved")
    thread.update_counts()
    client.force_login(ada)
    page = client.get(thread.forum_url()).content.decode()
    assert "This thread is locked." in page and "heckle-form" not in page


def test_a_thread_s_address_is_corrected(client, general):
    thread = Thread.objects.create(category=general, title="Old title")
    Comment.objects.create(target=thread, name="ada", body="Hi.", status="approved")
    thread.update_counts()
    response = client.get(f"/forum/general/{thread.pk}-wrong/?heckle=approved")
    assert response.status_code == 301
    assert response.url == f"{thread.forum_url()}?heckle=approved"
    assert client.get(f"/forum/other/{thread.pk}-old-title/").status_code == 404


def test_a_category_s_slug_avoids_the_forum_s_paths(db):
    from django.core.exceptions import ValidationError

    from tests.models import Course

    with pytest.raises(ValidationError):
        Category(name="New", slug="new").full_clean()
    course = Course.objects.create(title="New")
    category = Category.for_subject(course)
    assert category.slug == "new-2" and category.name == "New"
    assert Category.for_subject(course) == category


def test_the_admins_list_the_forum(admin_client, general):
    Thread.objects.create(category=general, title="Units")
    for path in ("category", "thread", "subscription"):
        assert admin_client.get(f"/admin/exedra/{path}/").status_code == 200


@pytest.mark.skipif(
    not hasattr(heckle_models, "Flag"), reason="reports need django-heckle 0.4"
)
def test_a_post_is_reported_from_its_thread(client, general, ada, babbage):
    import re

    from heckle.models import Flag

    thread = Thread.objects.create(category=general, title="Units")
    post = Comment.objects.create(
        target=thread, name="ada", body="Rude.", status="approved", user=ada
    )
    thread.update_counts()
    client.force_login(babbage)
    page = client.get(thread.forum_url() + f"?report={post.pk}").content.decode()
    assert "Report the comment by ada" in page
    fields = dict(
        re.findall(r'type="hidden" name="(comment|next)" value="([^"]*)"', page)
    )
    response = client.post("/comments/report/", fields | {"reason": "rude"})
    assert response.url == f"{thread.forum_url()}?heckle=reported#comments"
    assert "the moderators have been told" in client.get(response.url).content.decode()
    assert Flag.objects.get().comment == post
