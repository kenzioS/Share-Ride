from django.apps import AppConfig


class RidesConfig(AppConfig):
    name = 'rides'

    def ready(self):
            from rides import signals  # noqa: F401  (connects the receivers)
