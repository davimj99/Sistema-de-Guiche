from django.urls import path

from . import views

app_name = "ai_team"

urlpatterns = [
    path("", views.chat_page, name="home"),
    path("api/chat/", views.chat_api, name="chat_api"),
]
