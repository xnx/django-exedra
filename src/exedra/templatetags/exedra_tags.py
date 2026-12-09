from urllib.parse import urlencode

from django import template
from django.urls import reverse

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
    return list(
        Thread.objects.about(subject)
        .filter(general=False)
        .listed()
        .visible_to(user)
        .select_related("category")
    )


@register.simple_tag
def exedra_new_thread_url(subject):
    """The address of the form for a new thread about a subject."""
    return (
        reverse("exedra:new_about") + "?" + urlencode({"about": sign_subject(subject)})
    )
