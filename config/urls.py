from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("hijack/", include("hijack.urls")),
    # Адмінка останньою: на корені вона перехоплює решту адрес.
    path("", admin.site.urls),
]
