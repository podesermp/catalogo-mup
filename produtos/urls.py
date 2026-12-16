from django.urls import path

from . import views

app_name = "produtos"

urlpatterns = [
    path("", views.home, name="home"),
    path("produtos/", views.lista, name="lista"),
    path("produtos/<slug:slug>/", views.detalhe, name="detalhe"),
]
