"""Konfigurasi URL root proyek pengaduan madrasah."""
from django.contrib import admin
from django.urls import path, include
from django.views.generic.base import RedirectView
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.urls import re_path
from django.views.static import serve as media_serve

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
        login_required(media_serve),
        {'document_root': settings.MEDIA_ROOT},
    ),
]
