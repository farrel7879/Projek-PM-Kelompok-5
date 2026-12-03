from django.urls import path
from . import views as v

urlpatterns = [
    path("auth/login/", v.login),
    path("ingest/", v.ingest),
    path("titik/", v.titik_list),
    path("titik/<int:pk>/status/", v.titik_status),
    path("sesi/<int:pk>/sinyal/", v.sinyal),
    path("ringkasan/", v.ringkasan),
    path("rekap/export/", v.rekap_export),
]
