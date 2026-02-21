from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/question", views.question, name="question"),
    path("api/check", views.check_answer, name="check"),
]
