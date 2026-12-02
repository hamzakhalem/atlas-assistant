from django.contrib import admin
from django.urls import path

from assistant import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("api/question", views.api_question, name="api_question"),
    path("admin/", admin.site.urls),
]
