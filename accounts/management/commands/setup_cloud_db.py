"""
Inisialisasi database production (idempotent, aman dijalankan tiap deploy).

Jika belum ada pengguna sama sekali, dibuat satu akun admin. Sandi diambil dari
variabel lingkungan DJANGO_SUPERUSER_PASSWORD; bila kosong, akun dibuat TANPA sandi
yang bisa dipakai (admin harus menyetelnya lewat `createsuperuser`/`changepassword`
atau dengan mengisi variabel tersebut lalu deploy ulang). Data contoh
(initial_data.json) hanya dimuat dengan opsi --demo.
"""
import os
from django.core.management.base import BaseCommand
from django.core.management import call_command
from accounts.models import User


class Command(BaseCommand):
    help = 'Inisialisasi database production dengan akun admin awal jika database masih kosong'

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true',
                            help='Muat data contoh dari initial_data.json (jangan dipakai di production).')

    def handle(self, *args, **options):
        total_users = User.objects.count()
        password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')

        if total_users == 0:
            if options['demo']:
                call_command('loaddata', 'initial_data.json')
                self.stdout.write(self.style.SUCCESS('[OK] Data contoh dimuat.'))
            else:
                admin = User(
                    username=os.environ.get('DJANGO_SUPERUSER_USERNAME', 'admin'),
                    email=os.environ.get('DJANGO_SUPERUSER_EMAIL', 'admin@madrasah.sch.id'),
                    role=User.ROLE_ADMIN, is_staff=True, is_superuser=True, is_verified=True,
                )
                if password:
                    admin.set_password(password)
                else:
                    admin.set_unusable_password()
                    self.stdout.write(self.style.WARNING(
                        'DJANGO_SUPERUSER_PASSWORD kosong: admin dibuat tanpa sandi yang dapat dipakai.'))
                admin.save()
                self.stdout.write(self.style.SUCCESS('[OK] Akun admin awal dibuat.'))
        else:
            self.stdout.write(self.style.SUCCESS(f'[OK] Database sudah memiliki {total_users} pengguna.'))

        # Selaraskan role superuser bernama admin
        admin = User.objects.filter(username='admin', is_superuser=True).first()
        if admin and admin.role != User.ROLE_ADMIN:
            admin.role = User.ROLE_ADMIN
            admin.save()
