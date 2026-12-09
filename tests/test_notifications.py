"""Emails to a thread's subscribers, and unsubscribing."""

import re

from django.core import mail
from django.test import Client
from heckle.models import Comment

from exedra.models import Subscription, Thread
from tests.conftest import make_user, reply


def thread_with_post(category, author):
    thread = Thread.objects.create(category=category, title="Units", author=author)
    Comment.objects.create(
        target=thread,
        name=author.username,
        body="In SI?",
        status="approved",
        user=author,
    )
    Subscription.objects.create(user=author, thread=thread)
    thread.update_counts()
    return thread


def test_subscribers_are_emailed_when_a_post_is_approved(
    client, general, ada, babbage, admin_client
):
    thread = thread_with_post(general, ada)
    client.force_login(babbage)
    reply(client, thread.forum_url(), body="Yes, **SI**.")
    post = Comment.objects.latest("pk")
    mail.outbox.clear()  # the moderators'
    admin_client.post(
        "/admin/heckle/comment/", {"action": "approve", "_selected_action": [post.pk]}
    )
    (message,) = mail.outbox  # to ada, not to babbage, who wrote it
    assert message.to == ["ada@example.com"]
    assert message.subject == "New post in “Units”"
    assert "babbage has posted in “Units”:\n\nYes, **SI**." in message.body
    assert (
        f"https://forum.example{thread.forum_url()}#comment-{post.pk}" in message.body
    )
    unsubscribe = re.search(
        r"https://forum.example(/forum/unsubscribe/\S+/)", message.body
    )[1]
    assert (
        message.extra_headers["List-Unsubscribe"]
        == f"<https://forum.example{unsubscribe}>"
    )
    assert (
        message.extra_headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    )
    thread.refresh_from_db()
    assert thread.post_count == 2

    # Once only, however its status changes.
    for status in ("rejected", "approved"):
        post.status = status
        post.save()
    assert len(mail.outbox) == 1


def test_those_who_cannot_read_the_thread_are_not_emailed(client, tutors, ada, babbage):
    ada.groups.add(tutors.group)
    thread = thread_with_post(tutors, ada)
    Subscription.objects.create(user=babbage, thread=thread)
    tutor = make_user("tutor", is_staff=True)
    client.force_login(tutor)
    reply(client, thread.forum_url(), body="Noted.")  # staff: approved at once
    assert [m.to for m in mail.outbox] == [["ada@example.com"]]


def test_unsubscribing_by_the_emailed_link(general, ada, babbage):
    thread = thread_with_post(general, ada)
    client = Client(enforce_csrf_checks=True)
    client.force_login(babbage)
    page = client.get(thread.forum_url()).content.decode()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page)[1]
    client.post(
        f"/forum/subscription/{thread.pk}/",
        {"subscribe": "1", "csrfmiddlewaretoken": token},
    )
    approved = Comment.objects.create(
        target=thread, name="x", body="New.", status="pending"
    )
    approved.status = "approved"
    approved.save()
    (message,) = [m for m in mail.outbox if m.to == ["babbage@example.com"]]
    path = re.search(r"https://forum.example(/forum/unsubscribe/\S+/)", message.body)[1]

    anyone = Client(enforce_csrf_checks=True)
    page = anyone.get(path).content.decode()  # as a mail scanner would
    assert "Stop the emails about new posts in" in page
    assert Subscription.objects.filter(user=babbage).exists()
    page = anyone.post(path).content.decode()  # the one click, without a CSRF token
    assert "You will no longer be emailed" in page
    assert not Subscription.objects.filter(user=babbage).exists()
    assert "You are not emailed about this thread." in anyone.get(path).content.decode()
    assert anyone.get("/forum/unsubscribe/forged:token/").status_code == 404


def test_the_button_on_a_thread(client, general, ada, babbage):
    thread = thread_with_post(general, ada)
    client.force_login(babbage)
    page = client.get(thread.forum_url()).content.decode()
    assert "Email me about new posts" in page
    response = client.post(
        f"/forum/subscription/{thread.pk}/",
        {"subscribe": "1", "next": "https://evil.example/"},
    )
    assert response.url == thread.forum_url()
    assert (
        "You are emailed about new posts."
        in client.get(thread.forum_url()).content.decode()
    )
    client.post(f"/forum/subscription/{thread.pk}/", {"next": "/lessons/1/"})
    assert not Subscription.objects.filter(user=babbage).exists()


def test_without_the_site_s_address_nobody_is_emailed(general, ada, settings, caplog):
    settings.EXEDRA_SITE_URL = ""
    thread = thread_with_post(general, ada)
    post = Comment.objects.create(
        target=thread, name="x", body="New.", status="pending"
    )
    post.status = "approved"
    post.save()
    assert not mail.outbox and "No EXEDRA_SITE_URL" in caplog.text
