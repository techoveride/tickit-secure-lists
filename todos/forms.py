from django import forms

from .models import Item, TodoList

# Django's CharField strips surrounding spaces, so "   " counts as empty and
# hits the "required" message below.


class TodoListForm(forms.ModelForm):
    class Meta:
        model = TodoList
        fields = ["name"]
        labels = {"name": "List name"}
        error_messages = {"name": {"required": "Please enter a list name. It can't be empty."}}


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["text"]
        labels = {"text": "Item"}
        error_messages = {"text": {"required": "Please enter the item text. It can't be empty."}}
