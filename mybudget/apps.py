from django.apps import AppConfig


class MybudgetConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'mybudget'
    verbose_name = 'Управление бюджетом'
