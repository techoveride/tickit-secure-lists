"""Views for lists and items.

Access control rule: every query for a list or an item is filtered by the
logged-in user. Another user's list or item is therefore "not found" (404),
whether the id comes from a URL or a form. State-changing views accept POST
only, and Django's CSRF middleware protects every POST.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import Truncator
from django.views.decorators.http import require_http_methods, require_POST

from .forms import ItemForm, TodoListForm
from .models import Item, TodoList

FILTERS = {"all", "open", "done"}


def _get_list(request, list_id):
    return get_object_or_404(TodoList.objects.owned_by(request.user), pk=list_id)


def _get_item(request, list_id, item_id):
    return get_object_or_404(Item, pk=item_id, todo_list_id=list_id, todo_list__owner=request.user)


def _back_to_list(todo_list, request):
    """Redirect to the list page, keeping the current All/Open/Done filter."""
    show = request.POST.get("show") or request.GET.get("show")
    response = redirect("todos:detail", list_id=todo_list.pk)
    if show in FILTERS and show != "all":
        response["Location"] += f"?show={show}"
    return response


@login_required
@require_http_methods(["GET", "POST"])
def index(request):
    if request.method == "POST":
        form = TodoListForm(request.POST)
        if form.is_valid():
            todo_list = form.save(commit=False)
            todo_list.owner = request.user
            todo_list.save()
            messages.success(request, f"Created “{todo_list.name}”.")
            return redirect("todos:detail", list_id=todo_list.pk)
    else:
        form = TodoListForm()
    lists = TodoList.objects.owned_by(request.user).with_counts()
    return render(request, "todos/index.html", {"lists": lists, "form": form, **_welcome(request, lists)})


def _welcome(request, lists):
    """The getting-started guide stays until the user ticks off a first item or hides it."""
    items = Item.objects.filter(todo_list__owner=request.user)
    has_list = lists.exists()
    has_item = has_list and items.exists()
    has_done = has_item and items.filter(done=True).exists()
    asked = request.GET.get("tips") == "1"
    hidden = request.session.get("hide_welcome", False)
    return {
        "show_welcome": asked or not (has_done or hidden),
        "welcome_steps": [
            ("Create a list", "Type a name like “Groceries” below and press Create list.", has_list),
            ("Add items", "Open the list and type each thing you need to do.", has_item),
            ("Tick them off", "Press the circle next to an item when it's done.", has_done),
        ],
    }


@login_required
@require_POST
def hide_welcome(request):
    request.session["hide_welcome"] = True
    return redirect("todos:index")


@login_required
@require_http_methods(["GET"])
def detail(request, list_id):
    todo_list = get_object_or_404(TodoList.objects.owned_by(request.user).with_counts(), pk=list_id)
    show = request.GET.get("show", "all")
    if show not in FILTERS:
        show = "all"
    items = todo_list.items.all()
    if show == "open":
        items = items.filter(done=False)
    elif show == "done":
        items = items.filter(done=True)
    return render(
        request,
        "todos/detail.html",
        {
            "todo_list": todo_list,
            "items": items,
            "show": show,
            "item_form": ItemForm(),
            "rename_form": TodoListForm(instance=todo_list),
            "done_count": todo_list.done_count,
        },
    )


@login_required
@require_POST
def rename_list(request, list_id):
    todo_list = _get_list(request, list_id)
    form = TodoListForm(request.POST, instance=todo_list)
    if form.is_valid():
        form.save()
        messages.success(request, "List renamed.")
    else:
        messages.error(request, "List name can't be empty, and must be 100 characters or fewer.")
    return _back_to_list(todo_list, request)


@login_required
@require_http_methods(["GET", "POST"])
def delete_list(request, list_id):
    """GET shows a confirmation page; POST deletes."""
    todo_list = _get_list(request, list_id)
    if request.method == "POST":
        name = todo_list.name
        todo_list.delete()
        messages.success(request, f"Deleted “{name}” and its items.")
        return redirect("todos:index")
    return render(request, "todos/confirm_delete.html", {"todo_list": todo_list})


@login_required
@require_POST
def add_item(request, list_id):
    todo_list = _get_list(request, list_id)
    form = ItemForm(request.POST)
    if form.is_valid():
        item = form.save(commit=False)
        item.todo_list = todo_list
        item.save()
        todo_list.save(update_fields=["updated_at"])
    else:
        messages.error(request, "Item text can't be empty, and must be 500 characters or fewer.")
    return _back_to_list(todo_list, request)


@login_required
@require_POST
def edit_item(request, list_id, item_id):
    item = _get_item(request, list_id, item_id)
    form = ItemForm(request.POST, instance=item)
    if form.is_valid():
        form.save()
        messages.success(request, "Item updated.")
    else:
        messages.error(request, "Item text can't be empty, and must be 500 characters or fewer.")
    return _back_to_list(item.todo_list, request)


@login_required
@require_POST
def toggle_item(request, list_id, item_id):
    item = _get_item(request, list_id, item_id)
    item.done = not item.done
    item.save(update_fields=["done", "updated_at"])
    text = Truncator(item.text).chars(60)
    if item.done:
        if not item.todo_list.items.filter(done=False).exists():
            messages.success(request, f"All done in “{item.todo_list.name}”. Nice work!")
        else:
            messages.success(request, f"Done: “{text}” is ticked off.")
    else:
        messages.info(request, f"“{text}” is open again.")
    return _back_to_list(item.todo_list, request)


@login_required
@require_POST
def delete_item(request, list_id, item_id):
    item = _get_item(request, list_id, item_id)
    todo_list = item.todo_list
    item.delete()
    messages.success(request, "Item deleted.")
    return _back_to_list(todo_list, request)


@login_required
@require_POST
def clear_completed(request, list_id):
    todo_list = _get_list(request, list_id)
    deleted, _ = todo_list.items.filter(done=True).delete()
    messages.success(request, f"Cleared {deleted} completed item{'s' if deleted != 1 else ''}.")
    return _back_to_list(todo_list, request)
