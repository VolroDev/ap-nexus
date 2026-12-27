from .base import *

SECRET_KEY = "test"
ALLOWED_HOSTS = ["testserver"]
# Ключ лише для тестів, жодних справжніх даних ним не зашифровано.
NEXUS_PASSWORD_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
