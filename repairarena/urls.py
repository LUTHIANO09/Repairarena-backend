from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/",  admin.site.urls),
    path("api/",    include("core.urls")),  # all our API endpoints start with /api/
]

# Serve uploaded files (certificates, photos, etc.) in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)