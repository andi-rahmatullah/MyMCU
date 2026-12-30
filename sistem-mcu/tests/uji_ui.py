"""Uji alur antarmuka (tanpa membuka browser).  python tests/uji_ui.py"""
import os, sys, tempfile, time
from pathlib import Path
tmp = Path(tempfile.mkdtemp())
os.environ["MCU_DB_URL"] = f"sqlite:///{tmp/'ui.db'}"
from cryptography.fernet import Fernet
os.environ["MCU_KUNCI"] = Fernet.generate_key().decode()
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
from streamlit.testing.v1 import AppTest
from mcu import layanan as L

APP = str(ROOT / "app.py")

def tidak_error(at, tahap):
    assert not at.exception, f"{tahap}: {[e.value for e in at.exception]}"

def tombol(at, teks):
    return [b for b in at.button if teks in b.label][0]

def app_login(user, **state):
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["user"] = user; at.session_state["aktif"] = time.time()
    for k, v in state.items():
        at.session_state[k] = v
    return at.run()

# ---- 1. admin pertama + login
at = AppTest.from_file(APP, default_timeout=120).run(); tidak_error(at, "awal")
assert any("admin pertama" in s.value for s in at.subheader), "form admin pertama tidak muncul"
t = at.text_input
t[0].set_value("micu"); t[1].set_value("Micu Admin"); t[2].set_value("lemah"); t[3].set_value("lemah")
at.button[0].click().run()
assert any("10 karakter" in e.value for e in at.error), [e.value for e in at.error]
t = at.text_input; t[2].set_value("SandiKuat2026x"); t[3].set_value("SandiKuat2026x"); at.button[0].click().run(); tidak_error(at, "buat admin")
t = at.text_input; t[0].set_value("micu"); t[1].set_value("salah"); at.button[0].click().run()
assert any("salah" in e.value for e in at.error)
t = at.text_input; t[0].set_value("micu"); t[1].set_value("SandiKuat2026x"); at.button[0].click().run(); tidak_error(at, "login")
user = at.session_state["user"]; assert user["peran"] == "admin"
assert any("Halo" in m.value for m in at.markdown), "dashboard tidak tampil setelah login"
print("1 admin pertama (sandi lemah ditolak), login salah ditolak, login benar -> Dashboard")

# ---- 2. wizard: muat contoh, pindah langkah, simpan
at.switch_page("halaman/form.py").run(); tidak_error(at, "form")
assert at.radio(key="langkah_pilih").value == "Data Pasien"
tombol(at, "Muat data contoh").click().run(); tidak_error(at, "muat contoh")
assert at.text_input(key="identitas.nama").value == "BUDI CONTOH"
tombol(at, "Lanjut").click().run(); tidak_error(at, "lanjut")
assert at.radio(key="langkah_pilih").value == "Tanda Vital"
tombol(at, "Kembali").click().run()
assert at.radio(key="langkah_pilih").value == "Data Pasien"
at.radio(key="langkah_pilih").set_value("Kesimpulan").run(); tidak_error(at, "langkah 5")
tombol(at, "Simpan ke database").click().run(); tidak_error(at, "simpan")
assert any("Tersimpan sebagai pemeriksaan" in s.value for s in at.success), [s.value for s in at.success]
rows = L.cari(user, ""); assert len(rows) == 1 and rows[0]["status"] == "draft", rows
tombol(at, "Simpan ke database").click().run(); assert len(L.cari(user, "")) == 1          # ubah, bukan baris baru
print("2 wizard 5 langkah: muat contoh, Lanjut/Kembali, simpan -> 1 rekaman, simpan ulang = ubah")

# ---- 3. dokumen tanpa berkas di disk
sebelum = set(Path("output").glob("*")) if Path("output").exists() else set()
tombol(at, "Buat dokumen Word").click().run(); tidak_error(at, "dokumen")
assert (set(Path("output").glob("*")) if Path("output").exists() else set()) == sebelum, "ada berkas pasien tertinggal di output/"
assert at.session_state["hasil"]
print("3 dokumen dibuat di memori:", list(at.session_state["hasil"]))

# ---- 4. keterangan hanya saat Tidak normal; radio tanpa pilihan '—'
at.radio(key="langkah_pilih").set_value("Pemeriksaan Fisik").run()
r = at.radio(key="fisik.kulit.ok"); assert r.options == ["Normal", "Tidak normal"], r.options
ket = lambda: {w.key for w in at.text_input if w.key and w.key.endswith(".ket")}
assert "fisik.kulit.ket" not in ket() and "fisik.hidung.ket" in ket()
at.radio(key="fisik.kulit.ok").set_value("Tidak normal").run(); assert "fisik.kulit.ket" in ket()
at.radio(key="fisik.kulit.ok").set_value("Normal").run(); assert "fisik.kulit.ket" not in ket()
print("4 keterangan muncul hanya saat Tidak normal; opsi radio = Normal / Tidak normal")

# ---- 5. data FINAL terkunci
rid = rows[0]["id"]
L.buat_user(user, "dokter1", "dr. Uji", "dokter", "Sementara2026b"); dok = L.masuk("dokter1", "Sementara2026b")
L.set_final(dok, [rid])
try:
    L.simpan_pemeriksaan(user, L.ambil(user, rid)["data"], id=rid); raise SystemExit("seharusnya ditolak")
except L.Gagal:
    pass
a5 = app_login(user, rec={"id": rid, "status": "final"}, _muat=L.ambil(user, rid)["data"])
a5.switch_page("halaman/form.py").run(); tidak_error(a5, "form final")
assert all(w.disabled for w in a5.text_input if w.key and w.key.startswith("identitas.")), "isian tidak terkunci"
assert tombol(a5, "Simpan ke database").disabled
print("5 data FINAL: isian terkunci dan tombol simpan nonaktif")

# ---- 6. halaman lain, dan peran dokter tidak punya menu admin
for hal in ("halaman/dashboard.py", "halaman/data.py", "halaman/akun.py", "halaman/admin.py"):
    a = app_login(user); a.switch_page(hal).run(); tidak_error(a, hal)
ad = app_login(dok)
assert "Pengaturan Admin" not in " ".join(str(l.value) for l in ad.sidebar.markdown), "menu admin bocor ke dokter"
adm_sendiri = AppTest.from_file(str(ROOT / "halaman/admin.py"), default_timeout=120)   # penjaga di dalam halaman (lapis kedua)
adm_sendiri.session_state["user"] = dok; adm_sendiri.run()
assert any("hanya untuk admin" in e.value for e in adm_sendiri.error), "halaman admin tidak menolak non-admin"
print("6 dashboard/data/akun/admin tampil; halaman admin menolak non-admin")

# ---- 7. buka dari Data tersimpan -> form (muat rekaman) dan pencarian global
a7 = app_login(user); a7.switch_page("halaman/data.py").run()
a7.session_state["tabel_data"] = {"selection": {"rows": [0], "columns": [], "cells": []}}; a7.run()
tombol(a7, "Buka di form").click().run(); tidak_error(a7, "buka di form")
assert a7.text_input(key="identitas.nama").value == "BUDI CONTOH" and a7.session_state["rec"]["id"] == rid
a8 = app_login(user)
a8.text_input(key="cari_global").set_value("budi").run(); tidak_error(a8, "cari global")
tombol(a8, "Buka").click().run(); tidak_error(a8, "buka dari pencarian")
assert a8.session_state["rec"]["id"] == rid
print("7 Buka dari Data Pasien dan dari kotak pencarian global memuat rekaman ke form")

# ---- 8. sesi habis
a = AppTest.from_file(APP, default_timeout=120)
a.session_state["user"] = user; a.session_state["aktif"] = 0; a.run()
assert "user" not in a.session_state and any("Sesi berakhir" in w.value for w in a.warning)
print("8 sesi otomatis berakhir setelah tidak aktif")
print("SEMUA UJI UI LULUS")
