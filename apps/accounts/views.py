"""Account views: registration, login and logout."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from .forms import RegisterForm


@csrf_protect
@require_http_methods(["GET", "POST"])
def register(request):
    """Create a new developer account and sign in immediately."""
    if request.user.is_authenticated:
        return redirect("projects:list")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome, {user.username}. Your workspace is ready.")
        return redirect("projects:list")

    return render(request, "accounts/register.html", {"form": form})
