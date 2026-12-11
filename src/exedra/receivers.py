"""What follows a post in a thread, from heckle's signals: the poster is subscribed,
the thread's counts are brought up to date, and, once the post is approved, the
subscribers are emailed."""

from django.contrib.contenttypes.models import ContentType
from django.dispatch import receiver
from heckle.signals import comment_moderated, comment_posted

from . import notifications
from .models import Reader, Subscription, Thread


def thread_of(post):
    if post.content_type_id != ContentType.objects.get_for_model(Thread).pk:
        return None
    return Thread.objects.filter(pk=post.object_pk).first()


@receiver(comment_posted)
def post_posted(sender, comment, request=None, **kwargs):
    thread = thread_of(comment)
    if thread is None:
        return
    if (
        comment.user_id
        and not Reader.objects.filter(
            user_id=comment.user_id, subscribe_when_posting=False
        ).exists()
    ):
        Subscription.objects.get_or_create(user_id=comment.user_id, thread=thread)
    thread.update_counts()
    notifications.notify(comment, thread, request)


@receiver(comment_moderated)
def post_moderated(sender, comment, **kwargs):
    thread = thread_of(comment)
    if thread is None:
        return
    thread.update_counts()
    notifications.notify(comment, thread)
