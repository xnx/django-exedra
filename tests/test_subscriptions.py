"""A reader's subscriptions page, and their settings for emails and subscribing."""

from django.core import mail
from heckle.models import Comment

from exedra.models import Reader, Subscription, Thread
from tests.conftest import reply


def approve_new_post(thread, user, body="New."):
    post = Comment.objects.create(
        target=thread, name=user.username, body=body, user=user
    )
    post.status = Comment.Status.APPROVED
    post.save()
    return post


def test_the_subscriptions_page(client, general, ada, babbage):
    response = client.get("/forum/subscriptions/")
    assert response.status_code == 302 and "/accounts/login/" in response.url
    units = Thread.objects.create(category=general, title="Units")
    weights = Thread.objects.create(category=general, title="Weights")
    for thread in (units, weights):
        Subscription.objects.create(user=ada, thread=thread)
    approve_new_post(units, babbage)
    client.force_login(ada)
    page = client.get("/forum/subscriptions/").content.decode()
    assert '>Units</a> <span class="exedra-tag exedra-new">New</span>' in page
    assert ">Weights</a>" in page

    response = client.post(
        f"/forum/subscription/{weights.pk}/", {"next": "/forum/subscriptions/"}
    )
    assert response.url == "/forum/subscriptions/"
    assert list(ada.exedra_subscriptions.values_list("thread", flat=True)) == [units.pk]
    page = client.post("/forum/subscriptions/", {"action": "stop-all"}).content.decode()
    assert "You are no longer subscribed to any thread." in page
    assert not Subscription.objects.filter(user=ada).exists()
    assert "You are not subscribed to any thread." in page


def test_emails_can_be_stopped_for_every_thread(client, general, ada, babbage):
    thread = Thread.objects.create(category=general, title="Units")
    Subscription.objects.create(user=ada, thread=thread)
    client.force_login(ada)
    page = client.post("/forum/subscriptions/", {"subscribe": "1"}).content.decode()
    assert "Your settings are saved." in page
    assert Reader.objects.get(user=ada).emails is False
    approve_new_post(thread, babbage)
    assert not mail.outbox

    client.post("/forum/subscriptions/", {"emails": "1", "subscribe": "1"})
    approve_new_post(thread, babbage, body="Newer.")
    (message,) = mail.outbox
    assert (
        "All your subscriptions, and the emails for them all:\n"
        "https://forum.example/forum/subscriptions/"
    ) in message.body


def test_posting_need_not_subscribe(client, general, ada):
    thread = Thread.objects.create(category=general, title="Units")
    Comment.objects.create(target=thread, name="x", body="Hi.", status="approved")
    thread.update_counts()
    client.force_login(ada)
    client.post("/forum/subscriptions/", {"emails": "1"})
    reply(client, thread.forum_url(), body="A reply.")
    assert Comment.objects.filter(user=ada).exists()
    assert not Subscription.objects.filter(user=ada).exists()
