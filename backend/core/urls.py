"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from letico.views import user_view, session_view, signup_view, login_view, logout_view

from letico.team_views import dashboard_view, available_teams_view, create_team_view, join_team_view, rename_team_view, delete_team_view, update_team_location_view

from letico.challenge_views import team_detail_view, create_challenge_view, challenge_action_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/dashboard/', dashboard_view),
    path('api/teams/<int:team_id>/', team_detail_view),
    path('api/teams/<int:team_id>/challenges/', create_challenge_view),
    path('api/teams/<int:team_id>/challenges/<int:challenge_id>/actions/', challenge_action_view),
    path('api/teams/available/', available_teams_view),
    path('api/teams/create/', create_team_view),
    path('api/teams/<int:team_id>/join/', join_team_view),
    path('api/teams/<int:team_id>/rename/', rename_team_view),
    path('api/teams/<int:team_id>/location/', update_team_location_view),
    path('api/teams/<int:team_id>/delete/', delete_team_view),
    path('user', user_view),
    path('api/auth/session/', session_view),
    path('api/auth/signup/', signup_view),
    path('api/auth/login/', login_view),
    path('api/auth/logout/', logout_view),
]
