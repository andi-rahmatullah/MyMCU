"""Halaman Akun Saya: Informasi profil pengguna dan formulir ganti kata sandi."""
import streamlit as st
from mcu import layanan as L, tampilan as T

USER = st.session_state["user"]


# =========================================================
# 1. HEADER HALAMAN
# =========================================================
def tampilkan_header():
    st.markdown(
        T.judul_halaman(
            eyebrow="AKUN",
            judul="Akun Saya",
            sub="Kata sandi dan informasi akun Anda.",
        ),
        unsafe_allow_html=True,
    )


# =========================================================
# 2. INFO PROFIL & FORM GANTI KATA SANDI
# =========================================================
def tampilkan_form_sandi():
    with st.container(key="kartu_data"):
        st.write(f"**{USER['nama']}** — username `{USER['username']}`, peran **{USER['peran']}**")
        st.divider()

        st.subheader("Ganti kata sandi")
        with st.form("ganti_sandi", clear_on_submit=True):
            lama = st.text_input("Kata sandi saat ini", type="password")
            baru_1 = st.text_input("Kata sandi baru (min. 10 karakter, huruf dan angka)", type="password")
            baru_2 = st.text_input("Ulangi kata sandi baru", type="password")

            if st.form_submit_button("Simpan kata sandi", type="primary"):
                if baru_1 != baru_2:
                    st.error("Kata sandi baru tidak sama.")
                else:
                    try:
                        L.ganti_password(USER, lama, baru_1)
                        st.success("Kata sandi berhasil diganti.")
                    except L.Gagal as e:
                        st.error(str(e))


# =========================================================
# EKSEKUSI UTAMA HALAMAN
# =========================================================
tampilkan_header()
tampilkan_form_sandi()