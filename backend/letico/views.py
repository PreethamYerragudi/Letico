import json

from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .forms import SignupForm


LOGIN_ERROR = "Username / password is incorrect."


def user_data(user):
    if not user.is_authenticated:
        return None
    return {"user_id": user.pk, "username": user.username, "email": user.email}


def read_payload(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or any(not isinstance(value, str) for value in data.values()):
        return None
    return data


@never_cache
@require_GET
def session_view(request):
    return JsonResponse({"user": user_data(request.user), "csrfToken": get_token(request)})


@never_cache
@require_POST
def signup_view(request):
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Please provide valid account details."}, status=400)
    form = SignupForm({
        "username": data.get("username", ""),
        "email": data.get("email", ""),
        "password1": data.get("password", ""),
        "password2": data.get("password", ""),
    })
    if not form.is_valid():
        return JsonResponse({"error": " ".join(
            str(message) for messages in form.errors.values() for message in messages
        )}, status=400)
    try:
        with transaction.atomic():
            user = form.save()
    except IntegrityError:
        return JsonResponse({"error": "An account with this username or email already exists."}, status=400)
    login(request, user)
    return JsonResponse({"user": user_data(user)}, status=201)


@never_cache
@require_POST
def login_view(request):
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": LOGIN_ERROR}, status=400)
    user = authenticate(request, username=data.get("username", "").strip(), password=data.get("password", ""))
    if user is None:
        return JsonResponse({"error": LOGIN_ERROR}, status=401)
    login(request, user)
    return JsonResponse({"user": user_data(user)})


@never_cache
@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({"user": None})


@require_GET
def user_view(request):
    return JsonResponse({"user": user_data(request.user)})
