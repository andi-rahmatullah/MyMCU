"""Halaman Dashboard dengan tampilan modern ala MediCore MCU Workspace."""
import base64
from pathlib import Path
from datetime import datetime
import streamlit as st
from mcu import layanan as L, tampilan as T

USER = st.session_state["user"]
ringkasan = L.ringkasan(USER)


# =========================================================
# 1. HELPER & HERO BANNER + GELOMBANG EKG
# =========================================================
def _load_svg_b64(path_file: str) -> str:
    p = Path(path_file)
    if not p.exists():
        return ""
    return base64.b64encode(p.read_bytes()).decode("utf-8")


def tampilkan_hero():
    tgl_hari_ini = datetime.now().strftime("%d %B %Y")
    b64_ekg = _load_svg_b64("assets/ekg_banner.svg")

    img_html = (
        f'<img class="mc-hero-ekg-img" src="data:image/svg+xml;base64,{b64_ekg}" alt="EKG" />'
        if b64_ekg
        else ""
    )

    st.markdown(
        f"""
        <div class="mc-hero">
            <div class="mc-hero-content">
                <div class="mc-hero-badge">📅 {tgl_hari_ini}</div>
                <h1>Dashboard Medical Check-Up</h1>
                <p>Pantau kelengkapan pemeriksaan, lanjutkan pengisian, dan tinjau draf hasil MCU dari satu tempat.</p>
            </div>
            {img_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


# =========================================================
# 2. BARIS 4 KARTU STATISTIK IKON
# =========================================================
def tampilkan_statistik():
    total = ringkasan.get("total", 0)
    draft = ringkasan.get("draft", 0)
    final = ringkasan.get("final", 0)
    hari_ini = ringkasan.get("hari_ini", 0)

    st.markdown(
        f"""
        <div class="mc-stat-grid">
            <div class="mc-stat-card">
                <div class="mc-stat-ikon biru">📋</div>
                <small>Total Data MCU</small>
                <b>{total}</b>
                <span>Tersimpan di database</span>
            </div>
            <div class="mc-stat-card">
                <div class="mc-stat-ikon hijau">✓</div>
                <small>Data Final</small>
                <b>{final}</b>
                <span>Siap dicetak & dikirim</span>
            </div>
            <div class="mc-stat-card">
                <div class="mc-stat-ikon ungu">〰️</div>
                <small>Diubah Hari Ini</small>
                <b>{hari_ini}</b>
                <span>Aktivitas terbaru</span>
            </div>
            <div class="mc-stat-card">
                <div class="mc-stat-ikon kuning">📝</div>
                <small>Draf Belum Selesai</small>
                <b>{draft}</b>
                <span>Perlu dilanjutkan</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =========================================================
# 3. AREA 2 KOLOM: PROGRES (KIRI) & SESI AKTIF (KANAN)
# =========================================================
def tampilkan_konten_bawah():
    kol_kiri, kol_kanan = st.columns([1.85, 1], gap="medium")

    with kol_kiri:
        with st.container(key="kartu_data"):
            st.markdown(
                """
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                    <b style="font-size:1.05rem; color:#0f172a;">Progres Pemeriksaan</b>
                    <span class="chip biru" style="margin:0;">Aktif</span>
                </div>
                <p style="color:#64748b; font-size:0.82rem; margin:0 0 16px 0;">
                    Ringkasan aktivitas pemeriksaan terbaru yang tersimpan.
                </p>
                """,
                unsafe_allow_html=True,
            )

            kelompok = [
                ("Pemeriksaan Dasar", 24, 24 if ringkasan.get("total", 0) else 0),
                ("Pemeriksaan Klinis", 34, 18 if ringkasan.get("total", 0) else 0),
                ("Poli Spesifik", 37, 0),
                ("Pemeriksaan Penunjang", 56, 0),
                ("Finalisasi", 8, 8 if ringkasan.get("final", 0) else 0),
            ]
            html_progres = ""
            for nama, maks, isi in kelompok:
                persen = int((isi / maks) * 100) if maks else 0
                html_progres += f"""
                <div class="mc-progres-baris">
                    <div class="mc-progres-label">{nama} <span>{isi}/{maks}</span></div>
                    <div class="mc-progres-track">
                        <div class="mc-progres-fill" style="width:{persen}%;"></div>
                    </div>
                </div>
                """
            st.markdown(html_progres, unsafe_allow_html=True)

    with kol_kanan:
        with st.container(key="kartu_info"):
            pasien_terbaru = (ringkasan.get("terbaru") or [None])[0]
            nama_pasien = pasien_terbaru["nama"] if pasien_terbaru else "Belum ada pasien"
            no_rm = (pasien_terbaru.get("no_rm") or "-") if pasien_terbaru else "-"
            inisial = "".join(k[0] for k in nama_pasien.split()[:2]).upper() or "MC"

            st.markdown(
                f"""
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">
                    <b style="font-size:1.05rem; color:#0f172a;">Sesi MCU Aktif</b>
                    <span class="chip biru" style="margin:0;">AKTIF</span>
                </div>
                <div class="pasien">
                    <div class="avatar muda" style="width:44px; height:44px; font-size:0.9rem;">{inisial}</div>
                    <div>
                        <b style="color:#0f172a;">{nama_pasien}</b>
                        <small>{no_rm}</small>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.selectbox(
                "Template aktif",
                ["PHR (FTW_F002 / F-003)", "PHM Baru", "EP 1"],
                key="template_aktif_dashboard",
            )

            if pasien_terbaru:
                st.caption("Siap dilanjutkan atau diekspor menjadi laporan PDF.")
            else:
                st.caption("Belum ada hasil untuk diekspor. Isi hasil pemeriksaan untuk membuat draf.")


# =========================================================
# EKSEKUSI
# =========================================================
tampilkan_hero()
tampilkan_statistik()
tampilkan_konten_bawah()