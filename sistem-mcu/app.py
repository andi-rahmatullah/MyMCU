"""Pintu masuk utama Aplikasi MCU. Jalankan dengan: streamlit run app.py"""
import json
import secrets
import tempfile
import time
from pathlib import Path
import os
os.environ["OPENPYXL_LXML"] = "False"

import streamlit as st
from mcu import db, keamanan, layanan as L, tampilan as T

# =========================================================
# 1. PENGATURAN AWAL, KEAMANAN, & SISTEM SESI LOKAL
# =========================================================
# Konfigurasi judul tab browser, ikon, dan lebar layar penuh
st.set_page_config(page_title="My MCU", page_icon="🩺", layout="wide")
# Terapkan desain CSS kustom dari mcu/tampilan.py
st.markdown(T.CSS, unsafe_allow_html=True)

# Siapkan database SQLite dan pastikan kunci enkripsi data pasien sudah ada
db.init()
keamanan.enkripsi({})

# Batas waktu diam sebelum otomatis logout (30 menit dalam satuan detik)
SESI_MAKS_DIAM = 30 * 60

# File penyimpanan sesi sementara di folder Temp komputer
FILE_SESI = Path(tempfile.gettempdir()) / "sistem_mcu_sesi_aktif.json"


def _boot_time() -> int:
    """
    Mengambil waktu kapan komputer terakhir dinyalakan.
- Jika memakai psutil: akurat sampai ke detiknya.
- Jika psutil belum terpasang: cadangan menggunakan tanggal hari ini (YYYYMMDD).
    """
    try:
        import psutil
        return int(psutil.boot_time())
    except Exception:
        return int(time.strftime("%Y%m%d"))


def _baca_semua_sesi() -> dict:
    """Membaca seluruh data sesi dari file JSON lokal."""
    if FILE_SESI.exists():
        try:
            data = json.loads(FILE_SESI.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def _tulis_semua_sesi(data: dict):
    """Menyimpan seluruh data sesi ke file JSON lokal."""
    FILE_SESI.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _simpan_sesi_token(token: str, user_dict: dict):
    """
    Menyimpan data user yang sedang login beserta:
- boot_time : penanda apakah komputer sudah dimatikan atau belum
- aktif     : waktu aktivitas terakhir (untuk timeout 30 menit)
    """
    data = _baca_semua_sesi()
    # Bersihkan sesi lama yang berasal dari sebelum komputer dimatikan
    boot_sekarang = _boot_time()
    data = {
        k: v
        for k, v in data.items()
        if isinstance(v, dict) and v.get("boot_time") == boot_sekarang
    }

    data[token] = {
        "user": user_dict,
        "boot_time": boot_sekarang,
        "aktif": time.time(),
    }
    data["_terakhir"] = token  # Simpan token terakhir agar tahan saat aplikasi restart
    _tulis_semua_sesi(data)


def _ambil_sesi_aktif(token_url: str | None = None):
    """
    Mencari sesi login yang masih valid:
1. Cek token di URL (?sesi=...) terlebih dahulu.
2. Jika URL kosong (misalnya setelah restart Streamlit), pakai token '_terakhir'.
3. Pastikan boot_time masih sama (komputer belum dimatikan).
    """
    data = _baca_semua_sesi()
    if not data:
        return None, None

    token = token_url or data.get("_terakhir")
    if not token or token == "_terakhir":
        return None, None

    info = data.get(token)
    if not info or info.get("boot_time") != _boot_time():
        return None, None

    return token, info


def _perbarui_waktu_aktif(token: str):
    """Memperbarui jam aktivitas terakhir user agar tidak terkena timeout."""
    if not token:
        return
    data = _baca_semua_sesi()
    if token in data and isinstance(data[token], dict):
        data[token]["aktif"] = time.time()
        _tulis_semua_sesi(data)


def _hapus_sesi_token(token: str):
    """Menghapus satu token sesi saat user klik tombol 'Keluar'."""
    data = _baca_semua_sesi()
    berubah = False
    if token in data:
        del data[token]
        berubah = True
    if data.get("_terakhir") == token:
        del data["_terakhir"]
        berubah = True
    if berubah:
        _tulis_semua_sesi(data)


def _bersihkan_sesi(pesan=None):
    """Mengosongkan sesi di memori, URL, dan file lokal sekaligus."""
    token_lama = st.session_state.pop("_sesi_token", None) or st.query_params.get("sesi")
    if token_lama:
        _hapus_sesi_token(token_lama)
    st.query_params.clear()
    st.session_state.clear()
    if pesan:
        st.session_state["pesan"] = pesan


# =========================================================
# 2. HALAMAN LOGIN & GANTI KATA SANDI
# =========================================================
def halaman_masuk():
    """Menampilkan formulir masuk atau pembuatan akun admin pertama."""
    with st.container(key="kartu_masuk"):
        st.markdown(T.merek_html(), unsafe_allow_html=True)
        if pesan := st.session_state.pop("pesan", None):
            st.warning(pesan)

        # Jika database belum punya user sama sekali, buat akun Admin pertama
        if not L.ada_user():
            st.subheader("Buat akun admin pertama")
            st.caption("Belum ada pengguna. Akun ini akan menjadi admin utama.")
            with st.form("admin_pertama"):
                u = st.text_input("Username")
                n = st.text_input("Nama lengkap")
                p1 = st.text_input("Kata sandi (min. 10 karakter, huruf & angka)", type="password")
                p2 = st.text_input("Ulangi kata sandi", type="password")
                if st.form_submit_button("Buat akun admin", type="primary"):
                    if p1 != p2:
                        st.error("Kata sandi tidak sama.")
                    else:
                        try:
                            L.buat_user_pertama(u, n, p1)
                            st.success("Akun admin dibuat. Silakan masuk.")
                            st.rerun()
                        except L.Gagal as e:
                            st.error(str(e))
            return

        # Form Login standar
        with st.form("masuk"):
            u = st.text_input("Username")
            p = st.text_input("Kata sandi", type="password")
            if st.form_submit_button("Masuk", type="primary"):
                try:
                    user_baru = L.masuk(u, p)
                    token_baru = secrets.token_urlsafe(16)
                    _simpan_sesi_token(token_baru, user_baru)

                    st.session_state["user"] = user_baru
                    st.session_state["_sesi_token"] = token_baru
                    st.session_state["aktif"] = time.time()
                    st.query_params["sesi"] = token_baru
                    st.rerun()
                except L.Gagal as e:
                    st.error(str(e))


def halaman_wajib_ganti(user):
    """Memaksa user mengganti kata sandi baru jika akun baru dibuat/direset admin."""
    st.title("Ganti kata sandi")
    st.info("Kata sandi Anda baru saja dibuat/direset oleh admin. Buat kata sandi baru.")
    with st.form("wajib_ganti"):
        lama = st.text_input("Kata sandi saat ini", type="password")
        b1 = st.text_input("Kata sandi baru (min. 10 karakter, huruf & angka)", type="password")
        b2 = st.text_input("Ulangi kata sandi baru", type="password")
        if st.form_submit_button("Simpan", type="primary"):
            if b1 != b2:
                st.error("Kata sandi baru tidak sama.")
            else:
                try:
                    L.ganti_password(user, lama, b1)
                    user["wajib_ganti"] = False
                    if token_aktif := st.session_state.get("_sesi_token"):
                        _simpan_sesi_token(token_aktif, user)
                    st.rerun()
                except L.Gagal as e:
                    st.error(str(e))


# =========================================================
# 3. KOMPONEN NAVIGASI (SIDEBAR KIRI)
# =========================================================
def gambar_sidebar(user, halaman_utama, halaman_bawah):
    """Menggambar menu navigasi di sisi kiri layar termasuk notifikasi."""
    ringkas = L.ringkasan(user)

    with st.sidebar:
        st.markdown(T.merek_html(), unsafe_allow_html=True)

        # Kotak pencarian cepat pasien berdasarkan Nama / No. RM
        st.markdown("<div class='label-menu'>PENCARIAN CEPAT</div>", unsafe_allow_html=True)
        cari_pasien = st.text_input(
            "Cari pasien",
            key="cari_sidebar",
            placeholder="🔍 Nama / No. RM...",
            label_visibility="collapsed",
        )
        if cari_pasien.strip() and st.session_state.get("_cari_sebelum") != cari_pasien:
            st.session_state["_cari_sebelum"] = cari_pasien
            st.session_state["cari_data"] = cari_pasien.strip()
            st.switch_page(P_DATA)

        # Daftar menu utama (Dashboard, Pemeriksaan, Data Pasien)
        st.markdown("<div class='label-menu'>MENU UTAMA</div>", unsafe_allow_html=True)
        for p in halaman_utama:
            with st.container(key=f"nav_{T.slug(p.title)}"):
                st.page_link(p)

        # Bagian bawah sidebar (Notifikasi, Pengaturan Admin, Profil Akun, & Tombol Keluar)
        with st.container(key="sb_bawah"):
            # Notifikasi dipindahkan dari topbar ke sidebar
            lewat = ringkas["lewat"]
            label_notif = f"Notifikasi ({lewat})" if lewat else "Notifikasi"
            with st.container(key="lonceng_sidebar"):
                with st.popover(label_notif, icon=":material/notifications:", use_container_width=True):
                    st.markdown("**Notifikasi**")
                    if lewat:
                        st.warning(f"{lewat} data melewati masa simpan.")
                    if ringkas["draft"]:
                        st.info(f"{ringkas['draft']} pemeriksaan masih **draft**.")
                    if not lewat and not ringkas["draft"]:
                        st.caption("Tidak ada pemberitahuan baru.")
                        
            for p in halaman_bawah:
                if p.url_path == "admin" and L.boleh(user, "kelola_user"):
                    with st.container(key=f"nav_{T.slug(p.title)}"):
                        st.page_link(p)

            p_akun = next((p for p in halaman_bawah if p.url_path == "akun"), None)
            if p_akun:
                st.markdown(
                    f"<style>.st-key-nav_akun_saya a::before {{ content: '{T.inisial(user['nama'])}' !important; font-weight: 700; font-size: 0.85rem; }}</style>",
                    unsafe_allow_html=True,
                )
                with st.container(key="nav_akun_saya"):
                    st.page_link(
                        p_akun,
                        label=f"**{user['nama']}**\n\n{user['peran'].capitalize()}",
                    )

            if st.button("Keluar", width="stretch", icon=":material/logout:"):
                L.keluar(user)
                _bersihkan_sesi("Anda sudah keluar.")
                st.rerun()


# =========================================================
# 4. EKSEKUSI UTAMA APLIKASI
# =========================================================
# Pulihkan sesi otomatis saat browser di-refresh (F5) ATAU saat aplikasi di-restart
if "user" not in st.session_state:
    token_url = st.query_params.get("sesi")
    token_valid, info_sesi = _ambil_sesi_aktif(token_url)
    if token_valid and info_sesi:
        st.session_state["user"] = info_sesi["user"]
        st.session_state["_sesi_token"] = token_valid
        st.session_state["aktif"] = info_sesi.get("aktif", time.time())
        st.query_params["sesi"] = token_valid
    elif token_url:
        st.query_params.clear()

user = st.session_state.get("user")

# Cek timeout jika tidak ada aktivitas selama 30 menit
if user and time.time() - st.session_state.get("aktif", 0) > SESI_MAKS_DIAM:
    L.keluar(user, "otomatis")
    _bersihkan_sesi("Sesi berakhir karena tidak ada aktivitas selama 30 menit. Silakan masuk lagi.")
    st.rerun()

# Jika belum login, tampilkan halaman masuk dan hentikan eksekusi di sini
if not user:
    halaman_masuk()
    st.stop()

# Perbarui waktu aktivitas terakhir
waktu_sekarang = time.time()
st.session_state["aktif"] = waktu_sekarang
_perbarui_waktu_aktif(st.session_state.get("_sesi_token"))

# Jika user wajib ganti kata sandi, arahkan ke halaman ganti sandi
if user.get("wajib_ganti"):
    halaman_wajib_ganti(user)
    st.stop()

# Daftarkan seluruh halaman aplikasi
P_DASH = st.Page("halaman/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True, url_path="dashboard")
P_FORM = st.Page("halaman/form.py", title="Pemeriksaan", icon=":material/assignment:", url_path="form")
P_DATA = st.Page("halaman/data.py", title="Data Pasien", icon=":material/groups:", url_path="data")
P_AKUN = st.Page("halaman/akun.py", title="Akun Saya", icon=":material/person:", url_path="akun")
P_ADMIN = st.Page("halaman/admin.py", title="Pengaturan Admin", icon=":material/settings:", url_path="admin")

# Susun menu (halaman Admin hanya muncul jika user punya hak akses kelola_user)
menu = [P_DASH, P_FORM, P_DATA, P_AKUN] + ([P_ADMIN] if L.boleh(user, "kelola_user") else [])
pg = st.navigation(menu, position="hidden")

# Render tampilan navigasi sidebar
st.markdown(T.css_menu_aktif(pg.title), unsafe_allow_html=True)
gambar_sidebar(user, [P_DASH, P_FORM, P_DATA], [P_AKUN, P_ADMIN])

# Pindah halaman jika ada permintaan redirect dari halaman lain
if tujuan := st.session_state.pop("_pindah", None):
    st.switch_page(tujuan)

# Jalankan halaman yang sedang aktif
pg.run()