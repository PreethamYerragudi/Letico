from rest_framework.decorators import api_view
from rest_framework.response import Response

user = "World"


@api_view(["GET"])
def user_view(request):
    return Response({"user": user})
