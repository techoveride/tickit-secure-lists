from django.urls import path

from . import views

app_name = "todos"

urlpatterns = [
    path("", views.index, name="index"),
    path("welcome/hide/", views.hide_welcome, name="hide_welcome"),
    path("lists/<int:list_id>/", views.detail, name="detail"),
    path("lists/<int:list_id>/rename/", views.rename_list, name="rename"),
    path("lists/<int:list_id>/delete/", views.delete_list, name="delete"),
    path("lists/<int:list_id>/clear-completed/", views.clear_completed, name="clear_completed"),
    path("lists/<int:list_id>/items/", views.add_item, name="add_item"),
    path("lists/<int:list_id>/items/<int:item_id>/edit/", views.edit_item, name="edit_item"),
    path("lists/<int:list_id>/items/<int:item_id>/toggle/", views.toggle_item, name="toggle_item"),
    path("lists/<int:list_id>/items/<int:item_id>/delete/", views.delete_item, name="delete_item"),
]
