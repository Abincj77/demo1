
from django.contrib import admin
from django.urls import path,include
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from django.conf import settings
import debug_toolbar
from django.conf.urls.static import static

schema_view = get_schema_view(
   openapi.Info(
      title="Jobzitr API",
      default_version='v1',
      description="API documentation for your project"
   ),
   public=True,
   permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path("customer/", include("customer.urls")),
   #  path('',include('tenants.urls')),
    path('user/',include('admin_operations.urls')),
    path('chat/',include('chat.urls')),
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),

]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.DEBUG:
    urlpatterns += [
        path('__debug__/', include(debug_toolbar.urls)),
    ]
