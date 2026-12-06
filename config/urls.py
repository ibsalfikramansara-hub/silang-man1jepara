"""Konfigurasi URL root proyek pengaduan madrasah."""
from django.contrib import admin
from django.urls import path, include
from django.views.generic.base import RedirectView
from django.conf import settings
import mimetypes
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.urls import re_path


@login_required
def media_serve(request, path):
    """Sajikan unggahan lewat storage aktif (disk lokal atau database); hanya untuk pengguna login."""
    try:
        f = default_storage.open(path) if default_storage.exists(path) else None
    except (ValueError, OSError):
        f = None
    if f is None:
        raise Http404
    ctype = mimetypes.guess_type(path)[0] or 'application/octet-stream'
    resp = FileResponse(f, content_type=ctype)
    resp['X-Content-Type-Options'] = 'nosniff'
    resp['Cache-Control'] = 'private, max-age=3600'
    return resp


urlpatterns = [
    path('', RedirectView.as_view(url='dashboard/', permanent=False)),  # Arahkan root ke dashboard
    path('admin/', admin.site.urls),
    path('', include('accounts.urls')),          # Login, logout, profil, dashboard
    path('pengaduan/', include('pengaduan.urls')),  # Modul pengaduan
    path('barang/', include('barang.urls')),       # Modul barang temuan & kehilangan
]

# Berkas unggahan (foto barang, bukti serah terima) hanya untuk pengguna yang login.
urlpatterns += [
    re_path(
        r'^%s(?P<path>.*)$' % settings.MEDIA_URL.lstrip('/'),
        media_serve,
    ),
]
