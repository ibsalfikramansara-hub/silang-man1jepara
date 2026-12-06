"""Storage Django yang menyimpan berkas unggahan di tabel database (untuk Vercel/serverless)."""
import mimetypes
import os
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    def _model(self):
        from accounts.models import BerkasUnggahan
        return BerkasUnggahan

    def _clean(self, name):
        return os.path.normpath(name.replace(chr(92), '/')).replace(chr(92), '/').lstrip('/')

    def _open(self, name, mode='rb'):
        obj = self._model().objects.get(path=self._clean(name))
        return ContentFile(bytes(obj.data), name=name)

    def _save(self, name, content):
        name = self._clean(name)
        data = content.read()
        ctype = getattr(content, 'content_type', '') or mimetypes.guess_type(name)[0] or ''
        self._model().objects.create(path=name, data=data, content_type=ctype, size=len(data))
        return name

    def get_available_name(self, name, max_length=None):
        name = self._clean(name)
        root, ext = os.path.splitext(name)
        while self.exists(name) or (max_length and len(name) > max_length):
            name = f'{root}_{uuid.uuid4().hex[:8]}{ext}'
            if max_length and len(name) > max_length:
                root = root[:max(1, max_length - len(ext) - 9)]
        return name

    def exists(self, name):
        return self._model().objects.filter(path=self._clean(name)).exists()

    def delete(self, name):
        self._model().objects.filter(path=self._clean(name)).delete()

    def size(self, name):
        return self._model().objects.get(path=self._clean(name)).size

    def url(self, name):
        from django.conf import settings
        return '/' + settings.MEDIA_URL.lstrip('/') + self._clean(name)
