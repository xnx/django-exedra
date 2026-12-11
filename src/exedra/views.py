from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from heckle import signals as heckle_signals
from heckle.avatars import avatar_key
from heckle.conf import display_name
from heckle.conf import setting as heckle_setting
from heckle.models import Comment
from heckle.moderation import notify_moderators, trusted
from heckle.rendering import link_count
from heckle.rendering import render as render_markdown

from . import conf, notifications, reading
from .forms import ThreadForm, load_subject
from .models import Category, Reader, Subscription, Thread


def index(request):
    """The categories that the visitor may read."""
    listed = Q(threads__post_count__gt=0)
    categories = list(
        Category.objects.visible_to(request.user)
        .select_related("group")
        .annotate(
            thread_count=Count("threads", filter=listed),
            latest=Max("threads__last_post_at"),
        )
    )
    new = reading.new_by_category(request.user, categories)
    for category in categories:
        category.new_count = new.get(category.pk, 0)
    return render(request, "exedra/index.html", {"categories": categories})


def category(request, slug):
    category = get_object_or_404(Category.objects.visible_to(request.user), slug=slug)
    threads = category.threads.listed().select_related("category")
    page = Paginator(threads, conf.setting("THREADS_PER_PAGE")).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "exedra/category.html",
        {
            "category": category,
            "page_obj": page,
            "threads": reading.mark_new(page.object_list, request.user),
        },
    )


def thread(request, slug, pk, thread_slug):
    thread = get_object_or_404(
        Thread.objects.visible_to(request.user).select_related("category"),
        pk=pk,
        category__slug=slug,
    )
    if thread.slug != thread_slug:
        query = f"?{request.GET.urlencode()}" if request.GET else ""
        return redirect(thread.forum_url() + query, permanent=True)
    user = request.user
    if thread.post_count == 0 and not (
        user.is_authenticated and (user.is_staff or user.pk == thread.author_id)
    ):
        raise Http404  # nothing approved yet, except to its author
    subscribed = (
        user.is_authenticated
        and Subscription.objects.filter(user=user, thread=thread).exists()
    )
    return render(
        request,
        "exedra/thread.html",
        {
            "thread": thread,
            "category": thread.category,
            "subject": thread.subject,
            "subject_url": conf.subject_url(thread.subject, request),
            "subscribed": subscribed,
        },
    )


def status_of_new_post(user, body):
    """What heckle would make of this post: approved if by staff or a trusted
    member, spam if it has too many links, else awaiting approval."""
    if user.is_staff:
        return Comment.Status.APPROVED
    if link_count(render_markdown(body)) > heckle_setting("MAX_LINKS"):
        return Comment.Status.SPAM
    if trusted(user):
        return Comment.Status.APPROVED
    return Comment.Status.PENDING


def start_thread(request, category, subject, title, body):
    """A new thread, with its first post (a heckle comment) by the user."""
    user = request.user
    fields = {"category": category, "title": title, "author": user}
    if subject is not None:
        fields["subject"] = subject
    name = display_name(user)[:100]
    with transaction.atomic():
        thread = Thread.objects.create(**fields)
        post = Comment.objects.create(
            target=thread,
            name=name,
            email=user.email or "",
            body=body,
            user=user,
            by_staff=user.is_staff,
            avatar_key=avatar_key(user.email or "", name),
            status=status_of_new_post(user, body),
        )
    heckle_signals.comment_posted.send(sender=Comment, comment=post, request=request)
    if post.status == Comment.Status.PENDING:
        notify_moderators(post, request)
    return thread, post


@login_required
def new_thread(request, slug=None):
    """A form for a new thread: in a category, or about a subject (?about=, signed),
    in the subject's category."""
    subject = None
    about = request.POST.get("about") or request.GET.get("about") or ""
    if slug is not None:
        category = get_object_or_404(
            Category.objects.visible_to(request.user), slug=slug
        )
    else:
        subject = load_subject(about)
        category = conf.category_for(subject) if subject is not None else None
        if category is None or not category.is_visible_to(request.user):
            raise Http404
    form = ThreadForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        thread, post = start_thread(request, category, subject, **form.cleaned_data)
        if post.status == Comment.Status.APPROVED:
            return redirect(f"{thread.forum_url()}?heckle=approved#comment-{post.pk}")
        return redirect(f"{thread.forum_url()}?heckle=pending#comments")
    return render(
        request,
        "exedra/new_thread.html",
        {
            "form": form,
            "category": category,
            "subject": subject,
            "subject_url": conf.subject_url(subject, request),
            "about": about if subject is not None else "",
        },
    )


@login_required
@require_POST
def subscription(request, pk):
    """Subscribe to a thread (`subscribe` set) or unsubscribe, then go back."""
    thread = get_object_or_404(Thread.objects.visible_to(request.user), pk=pk)
    if request.POST.get("subscribe"):
        Subscription.objects.get_or_create(user=request.user, thread=thread)
    else:
        Subscription.objects.filter(user=request.user, thread=thread).delete()
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        back, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        back = thread.forum_url()
    return redirect(back)


@csrf_exempt  # the one click of List-Unsubscribe comes from the mail client
@require_http_methods(["GET", "POST"])
def unsubscribe(request, token):
    """The link in each email: a page with a button (so that a mail scanner that
    follows links unsubscribes nobody), or a POST, which unsubscribes at once."""
    try:
        signing.loads(token, salt=notifications.SALT)
    except signing.BadSignature:
        return render(request, "exedra/unsubscribe.html", {"invalid": True}, status=404)
    subscription = notifications.subscription_for_token(token)
    done = False
    thread = subscription.thread if subscription is not None else None
    if request.method == "POST" and subscription is not None:
        subscription.delete()
        done = True
    return render(
        request,
        "exedra/unsubscribe.html",
        {"thread": thread, "done": done, "gone": subscription is None},
    )


@login_required
@require_POST
def mark_all_read(request):
    """Mark every thread as read, and go back to the forum."""
    reading.mark_all_read(request.user)
    return redirect("exedra:index")


@login_required
def subscriptions(request):
    """The threads the user is subscribed to, each with a button to stop (by the
    thread's own subscription button); the emails, and subscribing to the threads
    they post in, switched on or off; and stopping them all at once."""
    reader = Reader.objects.filter(user=request.user).first() or Reader(
        user=request.user
    )
    done = ""
    if request.method == "POST":
        if request.POST.get("action") == "stop-all":
            request.user.exedra_subscriptions.all().delete()
            done = "You are no longer subscribed to any thread."
        else:
            reader.emails = bool(request.POST.get("emails"))
            reader.subscribe_when_posting = bool(request.POST.get("subscribe"))
            reader.save()
            done = "Your settings are saved."
    followed = request.user.exedra_subscriptions.select_related(
        "thread__category"
    ).order_by("-thread__last_post_at", "-created")
    followed = list(followed)
    visible = set(
        Thread.objects.visible_to(request.user)
        .filter(pk__in=[s.thread_id for s in followed])
        .values_list("pk", flat=True)
    )
    threads = reading.mark_new(
        [s.thread for s in followed if s.thread_id in visible], request.user
    )
    return render(
        request,
        "exedra/subscriptions.html",
        {"reader": reader, "threads": threads, "done": done},
    )
