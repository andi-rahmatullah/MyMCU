"""Halaman Pengaturan Admin: Kelola pengguna, log audit, masa simpan, dan kunci keamanan."""
import os
import pandas as pd
import streamlit as st

from mcu import keamanan, layanan as L, tampilan as T
from mcu.db import DATA

USER = st.session_state["user"]


# =========================================================
# 1. HEADER & PENJAGA HAK AKSES
# =========================================================
def tampilkan_header():
    st.markdown(
        T.judul_halaman(
            eyebrow="PENGATURAN",
            judul="Pengaturan Admin",
            sub="Pengguna, log audit, penyimpanan, dan keamanan.",
        ),
        unsafe_allow_html=True,
    )
    if not L.boleh(USER, "kelola_user"):
        st.error("Halaman ini hanya untuk admin.")
        st.stop()


# =========================================================
# 2. TAB 1: KELOLA PENGGUNA (TAMBAH, UBAH PERAN, RESET SANDI)
# =========================================================
def _tab_pengguna():
    daftar_user = L.daftar_user(USER)
    df_user = pd.DataFrame(daftar_user).rename(
        columns={
            "username": "Username",
            "nama": "Nama",
            "peran": "Peran",
            "aktif": "Aktif",
            "terkunci": "Terkunci",
        }
    ).drop(columns="id")
    st.dataframe(df_user, hide_index=True, width="stretch")

    # Form Tambah Pengguna Baru
    st.subheader("Tambah pengguna")
    with st.form("tambah_user", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        u = c1.text_input("Username")
        n = c2.text_input("Nama lengkap")
        peran = c3.selectbox("Peran", list(L.PERAN), index=2)
        pw = c4.text_input("Kata sandi sementara", type="password")

        if st.form_submit_button("Tambah"):
            try:
                L.buat_user(USER, u, n, peran, pw)
                st.success("Pengguna dibuat. Mereka diminta mengganti kata sandi saat pertama masuk.")
                st.rerun()
            except L.Gagal as e:
                st.error(str(e))

    # Form Ubah Peran / Status & Reset Kata Sandi
    st.subheader("Ubah pengguna")
    pilih = st.selectbox(
        "Pilih pengguna",
        daftar_user,
        format_func=lambda x: f"{x['username']} ({x['peran']}{'' if x['aktif'] else ', nonaktif'})",
    )
    kol_peran, kol_sandi = st.columns(2)

    with kol_peran:
        peran_baru = st.selectbox(
            "Peran",
            list(L.PERAN),
            index=list(L.PERAN).index(pilih["peran"]),
            key=f"pr_{pilih['id']}",
        )
        aktif_baru = st.checkbox("Aktif", value=pilih["aktif"], key=f"ak_{pilih['id']}")
        if st.button("Simpan perubahan"):
            try:
                L.atur_user(USER, pilih["id"], peran=peran_baru, aktif=aktif_baru)
                st.success("Tersimpan.")
                st.rerun()
            except L.Gagal as e:
                st.error(str(e))

    with kol_sandi:
        with st.form("reset_sandi", clear_on_submit=True):
            pw2 = st.text_input("Kata sandi sementara baru", type="password")
            if st.form_submit_button("Reset kata sandi"):
                try:
                    L.reset_password(USER, pilih["id"], pw2)
                    st.success("Kata sandi direset; pengguna wajib menggantinya saat masuk.")
                except L.Gagal as e:
                    st.error(str(e))


# =========================================================
# 3. TAB 2: LOG AUDIT AKTIVITAS
# =========================================================
def _tab_log_audit():
    c1, c2, c3, c4 = st.columns(4)
    f_user = c1.text_input("Username")
    f_aksi = c2.text_input("Aksi (mis. login_gagal, lihat, cetak)")
    f_dari = c3.date_input("Dari", value=None, format="DD/MM/YYYY", key="a_dari")
    f_sampai = c4.date_input("Sampai", value=None, format="DD/MM/YYYY", key="a_sampai")

    baris = L.daftar_audit(USER, f_user, f_aksi.strip(), f_dari, f_sampai)
    st.caption(
        f"{len(baris)} catatan (terbaru dulu, maks. 1000). "
        "Log hanya memuat ID, tidak memuat nama atau isi pemeriksaan."
    )
    if baris:
        st.dataframe(pd.DataFrame(baris), hide_index=True, width="stretch")
        st.download_button("⬇️ Unduh CSV", L.audit_csv(baris), file_name="audit_mcu.csv", mime="text/csv")


# =========================================================
# 4. TAB 3: PENGATURAN MASA SIMPAN & HAPUS PERMANEN
# =========================================================
def _tab_penyimpanan():
    st.subheader("Masa simpan bawaan")
    st.caption(
        "Berlaku untuk data BARU: tanggal periksa + sekian tahun. 0 = tanpa batas waktu. "
        "Tentukan angkanya bersama unit Rekam Medis / bagian hukum RS sesuai aturan yang berlaku."
    )
    tahun = st.number_input(
        "Tahun",
        min_value=0,
        max_value=100,
        value=int(L.get_pengaturan("masa_simpan_tahun", "0") or 0),
    )
    if st.button("Simpan pengaturan"):
        L.set_pengaturan(USER, "masa_simpan_tahun", int(tahun))
        st.success("Tersimpan.")

    st.subheader("Hapus permanen")
    st.caption(
        "Hanya data yang sudah dihapus (dari menu Data tersimpan) atau sudah lewat masa simpan. "
        "Tidak bisa dibatalkan."
    )
    kandidat = {r["id"]: r for r in L.cari(USER, terhapus=True) + L.cari(USER, kedaluwarsa=True)}
    if not kandidat:
        st.info("Tidak ada data yang memenuhi syarat.")
        return

    df = pd.DataFrame([
        {
            "ID": r["id"],
            "Nama": r["nama"],
            "Tgl periksa": r["tgl_periksa"],
            "Alasan": "dihapus" if r["dihapus"] else "lewat masa simpan",
        }
        for r in kandidat.values()
    ])
    ev = st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="multi-row",
        key="tbl_purge",
    )
    pil = [int(df.iloc[i]["ID"]) for i in ev.selection.rows]
    ya = st.text_input("Ketik HAPUS PERMANEN untuk melanjutkan")
    if st.button(f"Hapus permanen {len(pil)} data", disabled=ya != "HAPUS PERMANEN" or not pil):
        st.success(f"{len(L.purge(USER, pil))} data dihapus permanen.")
        st.rerun()


# =========================================================
# 5. TAB 4: INFORMASI KUNCI ENKRIPSI & KEAMANAN
# =========================================================
def _tab_keamanan():
    st.subheader("Kunci enkripsi")
    sumber = "variabel lingkungan MCU_KUNCI" if os.environ.get("MCU_KUNCI") else str(DATA / "kunci.key")
    st.write(f"Isi pemeriksaan di database dienkripsi (AES). Kunci dibaca dari: `{sumber}`")
    st.warning(
        "**Salin file kunci ke tempat terpisah dari database** (mis. flashdisk yang disimpan aman). "
        "Tanpa kunci ini data TIDAK BISA dibuka lagi, dan siapa pun yang memegang database sekaligus kunci bisa membacanya."
    )
    if keamanan.kunci_baru_dibuat:
        st.error("Kunci baru dibuat pada sesi ini. Cadangkan sekarang.")

    st.subheader("Yang perlu diketahui")
    st.markdown(
        "- Nama dan No. RM tersimpan **tidak terenkripsi** (dibutuhkan untuk pencarian); isi pemeriksaan terenkripsi.\n"
        "- Aktifkan enkripsi disk (BitLocker) di komputer dan batasi akses ke folder `data/`.\n"
        "- Cadangkan `data/mcu.db` secara rutin ke lokasi aman.\n"
        "- Untuk dipakai beberapa orang lewat jaringan RS, bicarakan dengan IT RSPB (HTTPS, server, PostgreSQL)."
    )


# =========================================================
# EKSEKUSI UTAMA HALAMAN
# =========================================================
tampilkan_header()

tab_pengguna, tab_audit, tab_simpan, tab_aman = st.tabs(["Pengguna", "Log audit", "Penyimpanan", "Keamanan"])
with tab_pengguna:
    _tab_pengguna()
with tab_audit:
    _tab_log_audit()
with tab_simpan:
    _tab_penyimpanan()
with tab_aman:
    _tab_keamanan()