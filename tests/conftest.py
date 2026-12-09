import re

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache

from exedra.models import Category


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


def make_user(name, **fields):
    return get_user_model().objects.create_user(
        name, email=f"{name}@example.com", password="pw", **fields
    )


@pytest.fixture
def ada(db):
    return make_user("ada")


@pytest.fixture
def babbage(db):
    return make_user("babbage")


@pytest.fixture
def general(db):
    return Category.objects.create(name="General", slug="general")


@pytest.fixture
def tutors(db):
    """A category that only the group Tutors sees."""
    return Category.objects.create(
        name="Tutors' room", slug="tutors", group=Group.objects.create(name="Tutors")
    )


def form_fields(page):
    """The hidden fields of heckle's form in a page."""
    return dict(
        re.findall(r'type="hidden" name="(target|issued|parent)" value="([^"]*)"', page)
    )


def reply(client, url, body="A reply.", query=""):
    """Post in the thread whose posts are shown at `url`, through heckle's form."""
    page = client.get(url + query).content.decode()
    return client.post(
        "/comments/post/", form_fields(page) | {"body": body, "website": ""}
    )
