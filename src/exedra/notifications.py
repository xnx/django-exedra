"""Email to a thread's subscribers when a post in it is approved, each with a signed
link to unsubscribe (also given in the List-Unsubscribe header, which mail clients
offer as one click)."""

import logging

from django.core import signing
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.urls import reverse
from heckle.models import Comment

from .conf import setting, site_url
from .models import Notice, Reader, Subscription

SALT = "exedra.unsubscribe"
logger = logging.getLogger(__name__)


def unsubscribe_token(subscription):
    return signing.dumps([subscription.user_id, subscription.thread_id], salt=SALT)


def subscription_for_token(token):
    try:
        user_pk, thread_pk = signing.loads(token, salt=SALT)
    except (signing.BadSignature, TypeError, ValueError):
        return None
    return Subscription.objects.filter(user_id=user_pk, thread_id=thread_pk).first()


def notify(post, thread, request=None):
    """Email the thread's subscribers (but not the post's author, nor those who can
    no longer read the thread) about an approved post, once."""
    if post.status != Comment.Status.APPROVED:
        return 0
    _, new = Notice.objects.get_or_create(post=post)
    if not new:
        return 0
    base = site_url(request)
    if not base:
        logger.warning("No EXEDRA_SITE_URL: nobody was emailed about post %s", post.pk)
        return 0
    subscriptions = (
        Subscription.objects.filter(thread=thread)
        .exclude(user_id=post.user_id)
        .select_related("user")
    )
    silent = set(
        Reader.objects.filter(
            user__in=subscriptions.values("user"), emails=False
        ).values_list("user_id", flat=True)
    )
    messages = []
    for subscription in subscriptions:
        user = subscription.user
        if not user.is_active or not user.email or not thread.is_visible_to(user):
            continue
        if user.pk in silent:
            continue
        unsubscribe_url = base + reverse(
            "exedra:unsubscribe", args=[unsubscribe_token(subscription)]
        )
        context = {
            "post": post,
            "thread": thread,
            "post_url": f"{base}{thread.get_absolute_url()}#comment-{post.pk}",
            "unsubscribe_url": unsubscribe_url,
            "subscriptions_url": base + reverse("exedra:subscriptions"),
        }
        messages.append(
            EmailMessage(
                subject=f"New post in “{thread.title}”",
                body=render_to_string("exedra/email/notice.txt", context),
                from_email=setting("FROM_EMAIL") or None,
                to=[user.email],
                headers={
                    "List-Unsubscribe": f"<{unsubscribe_url}>",
                    "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
                },
            )
        )
    sent = 0
    for message in messages:  # each by the site's mailer, whatever the version
        try:
            sent += message.send()
        except Exception:  # the post stands; this notice is lost
            logger.exception("Could not email %s about post %s", message.to, post.pk)
    return sent
