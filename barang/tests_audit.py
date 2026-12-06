"""Tes keamanan & logika hasil audit: hak akses antar-peran, IDOR, klaim, pengguna, berkas."""
import json
from pathlib import Path
from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from pengaduan.models import KategoriPengaduan, Pengaduan
from barang.models import BarangTemuan, LaporanKehilangan, KlaimBarang

PW = 'Sandi-Uji-9xQ!'


def mk(username, role, **kw):
    return User.objects.create_user(username=username, password=PW, role=role, **kw)


class AuditBase(TestCase):
    def setUp(self):
        self.siswa = mk('siswa1', 'pelapor')
        self.siswa2 = mk('siswa2', 'pelapor')
        self.bk = mk('bk1', 'petugas_pengaduan')
        self.bk2 = mk('bk2', 'petugas_pengaduan')
        self.satpam = mk('satpam1', 'petugas_barang')
        self.kepala = mk('kepala1', 'kepala_madrasah')
        self.admin = mk('admin1', 'admin')
        self.kat = KategoriPengaduan.objects.create(nama='K1', petugas_penanggung_jawab=self.bk)
        self.p = Pengaduan.objects.create(judul='Rahasia', kategori=self.kat, pelapor=self.siswa,
                                          isi_pengaduan='isi', petugas_penanganan=self.bk, is_anonim=True)
        self.bt = BarangTemuan.objects.create(nama_barang='Dompet', deskripsi='d', lokasi_ditemukan='x',
                                              tanggal_ditemukan='2026-01-01', dipublikasikan=True,
                                              status='dipublikasikan', petugas_input=self.satpam)

    def get(self, user, url):
        self.client.logout()
        if user:
            self.client.force_login(user)
        return self.client.get(url)


class AksesTest(AuditBase):
    def test_login_salah_dan_anonim(self):
        r = self.client.post(reverse('accounts:login'), {'username': 'siswa1', 'password': 'salah'})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
        for name, args in [('accounts:dashboard', []), ('pengaduan:pengaduan_list', []),
                           ('pengaduan:pengaduan_detail', [self.p.pk]),
                           ('barang:papan_barang_temuan', []), ('barang:barang_temuan_detail_public', [self.bt.pk])]:
            self.client.logout()
            r = self.client.get(reverse(name, args=args), follow=True)
            self.assertIn('/login/', r.redirect_chain[-1][0], name)

    def test_anonim_tidak_500(self):
        urls = [reverse('pengaduan:pengaduan_tindak_lanjuti', args=[self.p.pk]),
                reverse('pengaduan:pengaduan_eskalasi', args=[self.p.pk]),
                reverse('pengaduan:pengaduan_edit', args=[self.p.pk]),
                reverse('pengaduan:pengaduan_hapus', args=[self.p.pk]),
                reverse('pengaduan:pengaduan_rating', args=[self.p.pk]),
                reverse('barang:klaim_verifikasi', args=[1]), reverse('barang:serah_terima_barang', args=[1]),
                reverse('barang:klaim_cetak_tanda_terima', args=[1])]
        k = KlaimBarang.objects.create(barang_temuan=self.bt, pelapor=self.siswa, alasan_klaim='a', detail_verifikasi='d')
        urls += [reverse('barang:klaim_verifikasi', args=[k.pk]), reverse('barang:serah_terima_barang', args=[k.pk]),
                 reverse('barang:klaim_cetak_tanda_terima', args=[k.pk])]
        for u in urls:
            self.client.logout()
            r = self.client.get(u)
            self.assertIn(r.status_code, (302, 404), u)
            if r.status_code == 302:
                self.assertIn('/login/', r['Location'], u)

    def test_idor_pengaduan(self):
        url = reverse('pengaduan:pengaduan_detail', args=[self.p.pk])
        self.assertEqual(self.get(self.siswa, url).status_code, 200)
        self.assertEqual(self.get(self.siswa2, url).status_code, 404)
        self.assertEqual(self.get(self.bk2, url).status_code, 404)  # petugas lain
        self.assertEqual(self.get(self.satpam, url).status_code, 404)
        for u in (self.bk, self.kepala, self.admin):
            self.assertEqual(self.get(u, url).status_code, 200, u.username)
        purl = reverse('pengaduan:pengaduan_petugas_detail', args=[self.p.pk])
        self.assertEqual(self.get(self.bk2, purl).status_code, 404)
        self.assertEqual(self.get(self.siswa, purl).status_code, 302)

    def test_idor_laporan_kehilangan(self):
        lap = LaporanKehilangan.objects.create(pelapor=self.siswa, nama_barang='Kunci', deskripsi='d',
                                               lokasi_terakhir_terlihat='x', tanggal_terakhir_terlihat='2026-01-01')
        url = reverse('barang:barang_laporan_kehilangan_detail', args=[lap.pk])
        self.assertEqual(self.get(self.siswa, url).status_code, 200)
        self.assertEqual(self.get(self.siswa2, url).status_code, 404)
        self.assertEqual(self.get(self.satpam, url).status_code, 200)

    def test_detail_tanpa_petugas_penanganan(self):
        self.p.petugas_penanganan = None
        self.p.save()
        for u, name in [(self.admin, 'pengaduan:pengaduan_petugas_detail'), (self.siswa, 'pengaduan:pengaduan_detail')]:
            self.assertEqual(self.get(u, reverse(name, args=[self.p.pk])).status_code, 200, name)

    def test_detail_barang_klaim_tanpa_petugas(self):
        self.bt.petugas_input = None
        self.bt.save()
        k = KlaimBarang.objects.create(barang_temuan=self.bt, pelapor=self.siswa, alasan_klaim='a', detail_verifikasi='d')
        self.assertEqual(self.get(self.satpam, reverse('barang:barang_temuan_detail', args=[self.bt.pk])).status_code, 200)
        self.assertEqual(self.get(self.satpam, reverse('barang:barang_klaim_detail', args=[k.pk])).status_code, 200)

    def test_menu_terlarang(self):
        for name in ['accounts:user_list', 'pengaduan:kategori_list', 'pengaduan:laporan_rekap',
                     'barang:barang_klaim_list', 'barang:pos_list', 'pengaduan:pengaduan_petugas_list']:
            r = self.get(self.siswa, reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertTrue(r['Location'].endswith('/dashboard/'), name)
        self.assertEqual(self.get(self.satpam, reverse('accounts:user_list')).status_code, 302)
        self.assertEqual(self.get(self.admin, reverse('accounts:user_list')).status_code, 200)
        self.assertEqual(self.get(self.kepala, reverse('pengaduan:laporan_rekap')).status_code, 200)

    def test_barang_tidak_dipublikasikan_tersembunyi(self):
        self.bt.dipublikasikan = False
        self.bt.save()
        url = reverse('barang:barang_temuan_detail_public', args=[self.bt.pk])
        self.assertEqual(self.get(self.siswa, url).status_code, 404)
        self.assertEqual(self.get(self.satpam, url).status_code, 200)
        r = self.get(self.siswa, reverse('barang:klaim_barang', args=[self.bt.pk]))
        self.assertEqual(r.status_code, 404)

    def test_klaim_tidak_bocor_ke_pelapor(self):
        KlaimBarang.objects.create(barang_temuan=self.bt, pelapor=self.siswa2, alasan_klaim='a', detail_verifikasi='RAHASIA-CIRI')
        r = self.get(self.siswa, reverse('barang:barang_temuan_detail_public', args=[self.bt.pk]))
        self.assertNotContains(r, 'siswa2')

    def test_media_butuh_login(self):
        r = self.get(None, '/media/barang_temuan/x.jpg')
        self.assertEqual(r.status_code, 302)


class KlaimLogicTest(AuditBase):
    def klaim(self, user):
        self.client.force_login(user)
        return self.client.post(reverse('barang:klaim_barang', args=[self.bt.pk]),
                                {'alasan_klaim': 'a', 'detail_verifikasi': 'd'})

    def test_klaim_ganda_diputuskan(self):
        self.klaim(self.siswa)
        self.klaim(self.siswa2)
        k1, k2 = KlaimBarang.objects.order_by('id')
        self.client.force_login(self.satpam)
        self.client.post(reverse('barang:klaim_verifikasi', args=[k1.pk]), {'status': 'ditolak', 'catatan_verifikasi': 'x'})
        self.bt.refresh_from_db()
        self.assertEqual(self.bt.status, 'diklaim_menunggu_verifikasi')  # masih ada klaim lain
        self.client.post(reverse('barang:klaim_verifikasi', args=[k2.pk]), {'status': 'terverifikasi', 'catatan_verifikasi': 'ok'})
        self.bt.refresh_from_db()
        self.assertEqual(self.bt.status, 'terverifikasi_diserahkan')

    def test_approve_menolak_klaim_lain(self):
        self.klaim(self.siswa)
        self.klaim(self.siswa2)
        k1, k2 = KlaimBarang.objects.order_by('id')
        self.client.force_login(self.satpam)
        self.client.post(reverse('barang:klaim_verifikasi', args=[k1.pk]), {'status': 'terverifikasi', 'catatan_verifikasi': 'ok'})
        k2.refresh_from_db()
        self.assertEqual(k2.status, 'ditolak')

    def test_barang_selesai_tidak_bisa_diklaim(self):
        self.bt.status = 'selesai'
        self.bt.save()
        self.klaim(self.siswa)
        self.assertEqual(KlaimBarang.objects.count(), 0)
        self.bt.refresh_from_db()
        self.assertEqual(self.bt.status, 'selesai')

    def test_status_menunggu_tidak_valid_untuk_verifikasi(self):
        self.klaim(self.siswa)
        k = KlaimBarang.objects.get()
        self.client.force_login(self.satpam)
        self.client.post(reverse('barang:klaim_verifikasi', args=[k.pk]), {'status': 'menunggu', 'catatan_verifikasi': ''})
        k.refresh_from_db()
        self.assertEqual(k.status, 'menunggu')


class PenggunaTest(AuditBase):
    def test_admin_tidak_bisa_hapus_diri_atau_user_beriwayat(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('accounts:user_hapus', args=[self.admin.pk]))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())
        self.client.post(reverse('accounts:user_hapus', args=[self.siswa.pk]))
        self.assertTrue(User.objects.filter(pk=self.siswa.pk).exists())
        self.client.post(reverse('accounts:user_hapus', args=[self.siswa2.pk]))
        self.assertFalse(User.objects.filter(pk=self.siswa2.pk).exists())

    def test_admin_tidak_bisa_turunkan_diri(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('accounts:user_edit', args=[self.admin.pk]),
                             {'username': 'admin1', 'role': 'pelapor', 'is_active': 'on'})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, 'admin')

    def test_sandi_lemah_ditolak(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('accounts:user_reset_password', args=[self.siswa.pk]),
                             {'new_password': '123456', 'confirm_password': '123456'})
        self.assertEqual(r.status_code, 200)
        self.siswa.refresh_from_db()
        self.assertTrue(self.siswa.check_password(PW))

    def test_pelapor_tidak_bisa_naik_role_via_profil(self):
        self.client.force_login(self.siswa)
        self.client.post(reverse('accounts:user_edit', args=[self.siswa.pk]), {'username': 'siswa1', 'role': 'admin'})
        self.siswa.refresh_from_db()
        self.assertEqual(self.siswa.role, 'pelapor')


class BerkasTest(TestCase):
    def test_seed_tanpa_hash_sandi(self):
        data = json.loads((Path(settings.BASE_DIR) / 'initial_data.json').read_text(encoding='utf8'))
        for o in data:
            if o['model'] == 'accounts.user':
                self.assertNotIn('pbkdf2', o['fields']['password'])

    def test_setup_cloud_db_tanpa_sandi_bawaan(self):
        from django.core.management import call_command
        call_command('setup_cloud_db', verbosity=0)
        a = User.objects.get(username='admin')
        self.assertFalse(a.has_usable_password())
        self.assertFalse(a.check_password('admin123'))


import base64
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')


@override_settings(DEFAULT_FILE_STORAGE='accounts.storage.DatabaseStorage')
class FotoDatabaseTest(AuditBase):
    def test_unggah_dan_sajikan_foto(self):
        self.client.force_login(self.satpam)
        r = self.client.post(reverse('barang:barang_temuan_input'), {
            'nama_barang': 'Tas', 'deskripsi': 'd', 'lokasi_ditemukan': 'x',
            'tanggal_ditemukan': '2026-01-02', 'dipublikasikan': 'on',
            'foto': SimpleUploadedFile('tas.png', PNG, content_type='image/png')})
        self.assertEqual(r.status_code, 302, getattr(r, 'context', None) and r.context['form'].errors)
        b = BarangTemuan.objects.get(nama_barang='Tas')
        self.assertTrue(b.foto.name)
        # login diperlukan
        self.client.logout()
        self.assertEqual(self.client.get(b.foto.url).status_code, 302)
        self.client.force_login(self.siswa)
        r = self.client.get(b.foto.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b''.join(r.streaming_content), PNG)
        self.assertEqual(self.client.get('/media/tidak/ada.png').status_code, 404)

    def test_foto_terlalu_besar_ditolak(self):
        self.client.force_login(self.satpam)
        besar = PNG + b'0' * (2 * 1024 * 1024)
        r = self.client.post(reverse('barang:barang_temuan_input'), {
            'nama_barang': 'Besar', 'deskripsi': 'd', 'lokasi_ditemukan': 'x', 'tanggal_ditemukan': '2026-01-02',
            'foto': SimpleUploadedFile('b.png', besar, content_type='image/png')})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(BarangTemuan.objects.filter(nama_barang='Besar').exists())
