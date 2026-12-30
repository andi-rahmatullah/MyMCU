"""Uji otomatis lapisan layanan. Jalankan:  python tests/uji_layanan.py   (memakai database sementara, data tidak tersentuh)"""
import os, sqlite3, sys, tempfile, json
from datetime import date, timedelta
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["MCU_DB_URL"] = f"sqlite:///{tmp/'uji.db'}"
from cryptography.fernet import Fernet
os.environ["MCU_KUNCI"] = Fernet.generate_key().decode()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import select
from mcu import db, layanan as L, keamanan

def harus_gagal(fn, *a, kata="", **k):
    try:
        fn(*a, **k)
    except L.Gagal as e:
        assert kata.lower() in str(e).lower(), f"pesan tak sesuai: {e}"
        return str(e)
    raise AssertionError(f"seharusnya Gagal: {fn.__name__} {kata}")

db.init()
assert not L.ada_user()
harus_gagal(L.buat_user_pertama, "admin", "Admin", "pendek1", kata="10 karakter")
harus_gagal(L.buat_user_pertama, "admin", "Admin", "hurufsajapanjang", kata="huruf dan angka")
L.buat_user_pertama("Admin", "Admin RS", "SandiKuat2026x")
harus_gagal(L.buat_user_pertama, "admin2", "X", "SandiKuat2026x", kata="sudah ada")
print("1 bootstrap admin ok")

# login & penguncian
harus_gagal(L.masuk, "tidakada", "apapun", kata="salah")
msg1 = harus_gagal(L.masuk, "admin", "salah", kata="salah")
adm = L.masuk("ADMIN ", "SandiKuat2026x")
assert adm["peran"] == "admin"
for _ in range(5):
    harus_gagal(L.masuk, "admin", "salah123456")
harus_gagal(L.masuk, "admin", "SandiKuat2026x", kata="terkunci")           # benar pun ditolak saat terkunci
with db.sesi() as s:                                                           # simulasi waktu kunci habis
    u = s.scalar(select(db.User).where(db.User.username == "admin")); u.terkunci_sampai = None
adm = L.masuk("admin", "SandiKuat2026x")
print("2 login, pesan seragam, penguncian ok")

# pengguna & peran
uid_p = L.buat_user(adm, "petugas1", "Petugas Satu", "petugas", "Sementara2026a")
uid_d = L.buat_user(adm, "dokter1", "dr. Satu", "dokter", "Sementara2026b")
harus_gagal(L.buat_user, adm, "petugas1", "dup", "petugas", "Sementara2026c", kata="dipakai")
pet = L.masuk("petugas1", "Sementara2026a"); dok = L.masuk("dokter1", "Sementara2026b")
assert pet["wajib_ganti"] is True
harus_gagal(L.ganti_password, pet, "Sementara2026a", "Sementara2026a", kata="berbeda")
L.ganti_password(pet, "Sementara2026a", "PetugasBaru2026")
pet = L.masuk("petugas1", "PetugasBaru2026"); assert pet["wajib_ganti"] is False
harus_gagal(L.daftar_user, pet, kata="izin")
harus_gagal(L.atur_user, adm, adm["id"], aktif=False, kata="minimal satu admin")
harus_gagal(L.atur_user, adm, adm["id"], peran="petugas", kata="minimal satu admin")
print("3 pengguna, ganti sandi, perlindungan admin terakhir ok")

# data pemeriksaan
data = {"identitas": {"nama": "BUDI RAHASIA", "no_pendaftaran": "R001", "tgl_periksa": "2026-11-10", "perusahaan": "PT UJI"},
        "fisik": {"hidung": {"ok": False, "ket": "Deviasi septum RAHASIAKLINIS"}}}
r = L.simpan_pemeriksaan(pet, data); pid = r["id"]
assert r["status"] == "draft" and r["masa_simpan_sampai"] is None
raw = sqlite3.connect(tmp / "uji.db").execute("select data from pemeriksaan").fetchone()[0]
assert "RAHASIAKLINIS" not in raw and "septum" not in raw, "isi pemeriksaan tidak terenkripsi!"
assert L.ambil(pet, pid)["data"]["fisik"]["hidung"]["ket"].endswith("RAHASIAKLINIS")
harus_gagal(L.simpan_pemeriksaan, pet, {"identitas": {"nama": " ", "tgl_periksa": "2026-01-01"}}, kata="nama")
harus_gagal(L.simpan_pemeriksaan, pet, {"identitas": {"nama": "A"}}, kata="tanggal")
assert L.cek_duplikat(pet, data) == [pid] and L.cek_duplikat(pet, data, kecuali_id=pid) == []
print("4 simpan/ambil, enkripsi isi, validasi, duplikat ok")

# final, izin
harus_gagal(L.set_final, pet, [pid], kata="izin")
L.set_final(dok, [pid])
harus_gagal(L.simpan_pemeriksaan, pet, data, id=pid, kata="final")
harus_gagal(L.hapus, dok, [pid], kata="izin")
harus_gagal(L.set_final, pet, [pid], final=False, kata="izin")
L.set_final(dok, [pid], final=False)
data["identitas"]["perusahaan"] = "PT BARU"
assert L.simpan_pemeriksaan(pet, data, id=pid)["perusahaan"] == "PT BARU"
print("5 alur final/buka kembali dan izin per peran ok")

# pencarian
L.simpan_pemeriksaan(pet, {"identitas": {"nama": "SITI 100%_X", "tgl_periksa": "2026-11-11"}})
assert len(L.cari(pet, "budi")) == 1 and len(L.cari(pet, "R001")) == 1 and len(L.cari(pet, "")) == 2
assert len(L.cari(pet, "%")) == 1 and len(L.cari(pet, "100%_")) == 1          # wildcard tidak dianggap pola
assert len(L.cari(pet, status="final")) == 0
harus_gagal(L.cari, pet, terhapus=True, kata="admin")
print("6 pencarian ok")

# masa simpan, hapus lunak, purge
L.set_pengaturan(adm, "masa_simpan_tahun", 5)
r2 = L.simpan_pemeriksaan(pet, {"identitas": {"nama": "ANI", "tgl_periksa": "2026-02-28"}})
assert r2["masa_simpan_sampai"] == date(2031, 2, 28)
harus_gagal(L.atur_masa_simpan, pet, [r2["id"]], None, kata="izin")
L.atur_masa_simpan(dok, [r2["id"]], date.today() - timedelta(days=1))
assert [x["id"] for x in L.cari(adm, kedaluwarsa=True)] == [r2["id"]]
assert L.purge(adm, [pid]) == []                                              # belum dihapus/kedaluwarsa -> ditolak diam-diam
L.hapus(adm, [pid]); assert len(L.cari(pet, "budi")) == 0 and len(L.cari(adm, terhapus=True)) == 1
harus_gagal(L.ambil, pet, pid, kata="tidak ditemukan")
L.pulihkan(adm, [pid]); assert len(L.cari(pet, "budi")) == 1
L.hapus(adm, [pid])
assert sorted(L.purge(adm, [pid, r2["id"]])) == sorted([pid, r2["id"]])
harus_gagal(L.purge, dok, [1], kata="izin")
assert sqlite3.connect(tmp / "uji.db").execute("select count(*) from pemeriksaan where id=?", (pid,)).fetchone()[0] == 0
print("7 masa simpan, hapus lunak, pulihkan, purge ok")

# audit
a = L.daftar_audit(adm)
aksi = {x["aksi"] for x in a}
assert {"login", "login_gagal", "buat", "ubah", "lihat", "final", "buka_final", "hapus", "purge", "atur_masa_simpan"} <= aksi, aksi
teks = json.dumps(a, ensure_ascii=False)
assert "RAHASIA" not in teks and "BUDI" not in teks and "SITI" not in teks, "audit memuat data pasien!"
harus_gagal(L.daftar_audit, pet, kata="izin")
assert b"waktu,username" in L.audit_csv(a)
print("8 audit lengkap dan tanpa data pasien ok")

# kunci enkripsi salah -> gagal dengan pesan jelas (bukan data acak)
r3 = L.simpan_pemeriksaan(pet, {"identitas": {"nama": "TES KUNCI", "tgl_periksa": "2026-01-01"}})
asli = keamanan._fernet
keamanan._fernet = Fernet(Fernet.generate_key())
try:
    L.ambil(pet, r3["id"]); raise AssertionError("seharusnya gagal dengan kunci salah")
except ValueError as e:
    assert "kunci" in str(e).lower()
keamanan._fernet = asli
print("9 kunci enkripsi salah -> pesan jelas ok")
print("SEMUA UJI LULUS")
