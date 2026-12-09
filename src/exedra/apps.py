from django.apps import AppConfig


class ExedraConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "exedra"
    verbose_name = "Forum"

    def ready(self):
        from . import receivers  # noqa: F401
