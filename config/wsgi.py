"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
app = application

# Inisialisasi otomatis skema database & akun admin awal (Serverless Vercel):
# jalankan migrasi bila ada yang tertunda, lalu seed admin jika database masih kosong.
try:
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    from django.core.management import call_command

    executor = MigrationExecutor(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        call_command('migrate', interactive=False, verbosity=0)
    call_command('setup_cloud_db', verbosity=0)
except Exception as e:
    import logging
    logging.getLogger(__name__).warning(f"Inisialisasi startup database: {e}")
