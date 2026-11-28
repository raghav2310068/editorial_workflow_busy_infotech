from django.urls import path

from . import api

urlpatterns = [
    path("login/", api.login_view, name="api_login"),
    path("logout/", api.logout_view, name="api_logout"),
    path("signup/", api.signup_view, name="api_signup"),
    path("me/", api.me_view, name="api_me"),
    path("team/", api.team_view, name="api_team"),
    path("team/<int:user_id>/request-editor/", api.request_promotion_view, name="api_request_promotion"),
    path("team/promotions/<int:promotion_id>/approve/", api.approve_promotion_view, name="api_approve_promotion"),
    path("notifications/", api.notifications_view, name="api_notifications"),
    path("notifications/<int:notification_id>/read/", api.notification_read_view, name="api_notification_read"),
]
