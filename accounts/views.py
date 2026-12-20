from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.utils.decorators import method_decorator

from . import throttle
from .forms import LoginForm, SignUpForm

LOCKED_MESSAGE = "Too many failed attempts for this account. Please wait 15 minutes and try again."


@sensitive_post_parameters("password1", "password2")
def signup(request):
    if request.user.is_authenticated:
        return redirect("todos:index")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Welcome! Your account is ready. Create your first list below.")
            return redirect("todos:index")
    else:
        form = SignUpForm()
    return render(request, "registration/signup.html", {"form": form})


@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class ThrottledLoginView(LoginView):
    form_class = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "")
        if username and throttle.is_locked(username):
            # Don't even check the password while the account is locked.
            form = self.get_form_class()(request, initial={"username": username})
            context = self.get_context_data(form=form, locked_message=LOCKED_MESSAGE)
            return self.render_to_response(context, status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        username = self.request.POST.get("username", "")
        if username:
            throttle.record_failure(username)
        return super().form_invalid(form)

    def form_valid(self, form):
        throttle.reset(form.get_user().get_username())
        return super().form_valid(form)
