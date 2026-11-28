"""Root URL configuration for Editorial Workflow."""

from django.contrib import admin
from django.db import DatabaseError, connection
from django.http import FileResponse, HttpResponse
from django.urls import include, path
from django.views.decorators.http import require_GET
from pathlib import Path

from accounts.views import home_view


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return HttpResponse("database unavailable", status=503, content_type="text/plain")
    return HttpResponse("ok", content_type="text/plain")


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@require_GET
def react_app(request, path=""):
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file.open("rb"), content_type="text/html")
    return HttpResponse(
        "React build not found. Run npm install && npm run build in frontend/.",
        status=503,
    )


@require_GET
def react_asset(request, path):
    asset_file = (FRONTEND_DIR / "assets" / path).resolve()
    assets_dir = (FRONTEND_DIR / "assets").resolve()
    if assets_dir not in asset_file.parents or not asset_file.is_file():
        return HttpResponse("Not found", status=404)
    content_type = "text/javascript" if asset_file.suffix == ".js" else "text/css" if asset_file.suffix == ".css" else None
    return FileResponse(asset_file.open("rb"), content_type=content_type)

urlpatterns = [
    path("healthz", health_check, name="health_check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.api_urls")),
    path("api/", include("editorial.api_urls")),
    path("app/assets/<path:path>", react_asset),
    path("app/", react_app, name="react_app"),
    path("app/<path:path>", react_app),
    path("", home_view, name="home"),
    path("", include("accounts.urls")),
    path("", include("editorial.urls")),
]
