from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"users", views.UserViewSet, basename="user")
router.register(r"orgs", views.OrgViewSet, basename="org")
router.register(r"org-solicitations", views.OrganizationSolicitationViewSet, basename="org-solicitation")
router.register(r"projects", views.ProjectViewSet, basename="project")
router.register(r"imagined-speech-files", views.ImaginedSpeechFileViewSet, basename="imagined-speech-file")
router.register(r"timelines", views.TimelineFileViewSet, basename="timeline")

urlpatterns = [
    path("api/", include(router.urls)),
    path("api/health/", views.health_view, name="health"),
    path("api/dashboard/stats/", views.dashboard_stats_view, name="dashboard-stats"),
    path("api/datasets/export/", views.dataset_export_view, name="dataset-export"),
    path("api/auth/register/", views.auth_register_view, name="auth-register"),
    path("api/auth/login/", views.auth_login_view, name="auth-login"),
    path("api/auth/me/", views.auth_me_view, name="auth-me"),
    path("api/auth/logout/", views.auth_logout_view, name="auth-logout"),
]
