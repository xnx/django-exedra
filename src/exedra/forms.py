from django import forms
from django.contrib.contenttypes.models import ContentType
from django.core import signing
from django.core.exceptions import ObjectDoesNotExist
from heckle import antispam
from heckle.conf import setting as heckle_setting

SUBJECT_SALT = "exedra.subject"


def sign_subject(obj):
    """The subject of a new thread, signed, so that the link to start one about it
    cannot be pointed at anything else."""
    content_type = ContentType.objects.get_for_model(obj)
    return signing.dumps([content_type.pk, str(obj.pk)], salt=SUBJECT_SALT)


def load_subject(token):
    try:
        content_type_pk, pk = signing.loads(token or "", salt=SUBJECT_SALT)
        content_type = ContentType.objects.get_for_id(content_type_pk)
        return content_type.get_object_for_this_type(pk=pk)
    except (signing.BadSignature, ObjectDoesNotExist, TypeError, ValueError):
        return None


class ThreadForm(forms.Form):
    title = forms.CharField(max_length=150)
    body = forms.CharField(
        label="Post",
        widget=forms.Textarea(attrs={"rows": 8}),
        help_text="Markdown, with code between ``` lines.",
    )

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if len(body) > heckle_setting("MAX_LENGTH"):
            raise forms.ValidationError(
                f"Please keep your post under {heckle_setting('MAX_LENGTH')} characters."
            )
        return body

    def clean(self):
        data = super().clean()
        user = getattr(self.request, "user", None)
        if self.errors or user is None or user.is_staff:
            return data
        if antispam.rate_limited(f"user:{user.pk}"):
            raise forms.ValidationError(
                "You have posted several times in the last hour. Please try again later."
            )
        return data
