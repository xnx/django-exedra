from urllib.parse import urlencode

from django import template
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

from .. import reading
from ..forms import sign_subject
from ..models import Thread

register = template.Library()


@register.simple_tag
def exedra_general_thread(subject):
    """The subject's general thread (made if it has none), whose posts a page shows
    with {% heckle_comments thread template="exedra/posts.html" %}; None if the
    subject has no category."""
    return Thread.general_for(subject)


@register.simple_tag(takes_context=True)
def exedra_threads(context, subject):
    """The other threads about a subject that the visitor may read, with posts."""
    request = context.get("request")
    user = getattr(request, "user", None)
    return reading.mark_new(
        Thread.objects.about(subject)
        .filter(general=False)
        .listed()
        .visible_to(user)
        .select_related("category"),
        user,
    )


@register.simple_tag(takes_context=True)
def exedra_reading(context, comments):
    """For exedra/posts.html, with heckle's context: the posts (`comments`) that
    are new to the logged-in user, {"new": their ids, "first": the first's}, which
    they have now read; empty for anyone else."""
    if not comments or context.get("user") is None:
        return {}
    first = comments[0]
    if first.content_type_id != ContentType.objects.get_for_model(Thread).pk:
        return {}
    thread = Thread.objects.filter(pk=first.object_pk).first()
    new = reading.read(context["user"], thread, comments)
    return {"new": {p.pk for p in new}, "first": new[0].pk if new else None}


@register.simple_tag
def exedra_new_thread_url(subject):
    """The address of the form for a new thread about a subject."""
    return (
        reverse("exedra:new_about") + "?" + urlencode({"about": sign_subject(subject)})
    )
