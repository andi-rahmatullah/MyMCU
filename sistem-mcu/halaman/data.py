"""Halaman Data Pasien: Daftar baris kartu terstruktur ala IHC & pusat cetak dokumen."""
import base64
import io
import json
import math
from datetime import date

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from mcu import layanan as L, tampilan as T
from mcu.excel import buat_template
from mcu.generator import PERUSAHAAN, buat_bytes, buat_pdf_bytes, gabung_pdf_bytes

# =========================================================
# 1. INISIALISASI & HAK AKSES
# =========================================================
USER = st.session_state["user"]
BOLEH_FINAL = L.boleh(USER, "final")
BOLEH_BUKA = L.boleh(USER, "buka_final")
BOLEH_HAPUS = L.boleh(USER, "hapus")
BOLEH_EKSPOR = L.boleh(USER, "ekspor_json")

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MIME_PDF = "application/pdf"


def _hitung_umur(tgl_lahir_str: str, tgl_periksa_str: str = "") -> str:
    try:
        y, m, d = (int(x) for x in str(tgl_lahir_str).split("-"))
        lahir = date(y, m, d)
        if tgl_periksa_str:
            yp, mp, dp = (int(x) for x in str(tgl_periksa_str).split("-"))
            acuan = date(yp, mp, dp)
        else:
            acuan = date.today()
        umur = acuan.year - lahir.year - ((acuan.month, acuan.day) < (lahir.month, lahir.day))
        return f"({umur} th)" if umur >= 0 else ""
    except Exception:
        return ""


def _fmt_tgl_indo(iso: str) -> str:
    try:
        y, m, d = str(iso).split("-")
        return f"{d}-{m}-{y}"
    except Exception:
        return iso or "-"


def _buka_form_pasien(rec_id: int, langkah_tujuan: str = None):
    try:
        rec_lengkap = L.ambil(USER, rec_id)
        st.session_state["rec"] = {"id": rec_lengkap["id"], "status": rec_lengkap["status"]}
        st.session_state["_muat"] = rec_lengkap["data"]
        st.session_state.pop("_draf", None)
        st.session_state["langkah_pilih"] = langkah_tujuan or T.LANGKAH[0]
        st.switch_page("halaman/form.py")
    except L.Gagal as e:
        st.error(str(e))


def _buka_pdf_tab_baru(isi_pdf: bytes):
    """Membuka file PDF di tab baru browser memakai Blob URL (tanpa auto-download)."""
    b64 = base64.b64encode(isi_pdf).decode("utf-8")
    js = f"""
    <script>
        (function() {{
            const b64 = "{b64}";
            const byteChars = atob(b64);
            const byteNums = new Array(byteChars.length);
            for (let i = 0; i < byteChars.length; i++) {{
                byteNums[i] = byteChars.charCodeAt(i);
            }}
            const blob = new Blob([new Uint8Array(byteNums)], {{ type: "application/pdf" }});
            const url = URL.createObjectURL(blob);
            window.open(url, "_blank");
        }})();
    </script>
    """
    components.html(js, height=0, width=0)


# =========================================================
# 2. HEADER HALAMAN & TOMBOL EXPORT POJOK KANAN ATAS
# =========================================================
h1, h2 = st.columns([5.2, 1.3], vertical_alignment="center")
h1.markdown(
    T.judul_halaman("TRANSAKSI & REKAM MEDIS", "Daftar Pasien MCU",
                    "Cari nama pasien, lakukan perubahan per bagian pemeriksaan, atau cetak hasil."),
    unsafe_allow_html=True,
)
with h2:
    st.session_state["_tempat_export_atas"] = st.empty()


# =========================================================
# 3. KOTAK FILTER BERTINGKAT (ALA REFERENSI IHC)
# =========================================================
with st.container(key="kartu_filter"):
    f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.3, 2.3])
    with f1:
        tgl_dari = st.date_input("Tanggal Awal", value=None, format="DD-MM-YYYY", key="flt_dari")
    with f2:
        tgl_sampai = st.date_input("Tanggal Akhir", value=None, format="DD-MM-YYYY", key="flt_sampai")
    with f3:
        opsi_status = ["Semua Status", "Draft", "Final"]
        if BOLEH_HAPUS:
            opsi_status.extend(["Lewat Masa Simpan", "Terhapus (Sampah)"])
        pilihan_status = st.selectbox("Status Medis", opsi_status, key="flt_status")
    with f4:
        kata_kunci = st.text_input(
            "Pencarian nama atau no rekam medis",
            key="cari_data",
            placeholder="Ketik nama pasien, No. RM, atau perusahaan...",
        )

status_param = {"Draft": "draft", "Final": "final"}.get(pilihan_status)
kedaluwarsa_param = pilihan_status == "Lewat Masa Simpan"
terhapus_param = pilihan_status == "Terhapus (Sampah)"

daftar = L.cari(
    USER,
    q=kata_kunci,
    status=status_param,
    dari=tgl_dari,
    sampai=tgl_sampai,
    kedaluwarsa=kedaluwarsa_param,
    terhapus=terhapus_param,
)

# Isi tombol Export di pojok kanan atas
with st.session_state["_tempat_export_atas"].container():
    with st.popover("⬇️ Export", use_container_width=True, disabled=not daftar):
        st.caption(f"Ekspor {len(daftar)} data tampil:")
        df_ringkas = pd.DataFrame([
            {
                "ID": r["id"],
                "Tanggal Periksa": r["tgl_periksa"],
                "No. RM": r["no_rm"],
                "Nama Pasien": r["nama"],
                "Perusahaan": r["perusahaan"],
                "Status": r["status"].upper(),
                "Diubah Oleh": r["diubah_oleh"],
            }
            for r in daftar
        ])
        buf_xls = io.BytesIO()
        with pd.ExcelWriter(buf_xls, engine="openpyxl") as writer:
            df_ringkas.to_excel(writer, index=False, sheet_name="Daftar_MCU")
        st.download_button(
            "📊 Daftar Pasien (.xlsx)",
            buf_xls.getvalue(),
            file_name=f"Daftar_Pasien_MCU_{date.today().isoformat()}.xlsx",
            mime=MIME_XLSX,
            use_container_width=True,
        )
        if BOLEH_EKSPOR and st.button("📦 Cadangan Data (.json)", use_container_width=True):
            semua_json = [L.ambil(USER, r["id"]) for r in daftar]
            L.catat_ekspor_json(USER, f"{len(semua_json)}_data")
            st.download_button(
                "⬇️ Unduh File JSON",
                json.dumps(semua_json, ensure_ascii=False, indent=2),
                file_name=f"Backup_MCU_{date.today().isoformat()}.json",
                mime="application/json",
                use_container_width=True,
            )


# =========================================================
# 4. DAFTAR BARIS PESERTA TERSUSUN RAPI (ALA REFERENSI IHC)
# =========================================================
if not daftar:
    st.info("Tidak ada data pasien yang cocok dengan filter pencarian.")
    st.stop()

# Pengaturan Pagination (Display 10 / 25 / 50 per halaman)
total_data = len(daftar)
p_info, p_disp, p_hal = st.columns([4, 1.1, 1.2], vertical_alignment="center")
with p_disp:
    per_hal = st.selectbox("Display", [10, 25, 50], index=0, label_visibility="collapsed")
total_hal = max(1, math.ceil(total_data / per_hal))
with p_hal:
    hal_aktif = st.number_input("Halaman", min_value=1, max_value=total_hal, value=1, step=1, label_visibility="collapsed")

mulai = (hal_aktif - 1) * per_hal
selesai = min(mulai + per_hal, total_data)
p_info.caption(f"Menampilkan **{mulai + 1}** hingga **{selesai}** dari **{total_data}** data peserta (Halaman {hal_aktif} dari {total_hal})")

# Header Tabel Kustom
st.markdown("""
<div class="ihc-header-baris">
  <div class="kol-no">No</div>
  <div class="kol-tgl">Tanggal</div>
  <div class="kol-data">Data Peserta & Tindakan</div>
  <div class="kol-lok">Lokasi</div>
  <div class="kol-sts">Status Medis</div>
</div>
""", unsafe_allow_html=True)

# Render Setiap Pasien sebagai Baris Kartu Terstruktur
for idx_urut, r in enumerate(daftar[mulai:selesai], start=mulai + 1):
    try:
        detail = L.ambil(USER, r["id"])
        d = detail["data"]
    except L.Gagal:
        continue

    ident = d.get("identitas", {})
    ks = d.get("kesimpulan", {})
    is_final = detail["status"] == "final"
    is_dihapus = detail["dihapus"]
    umur_str = _hitung_umur(ident.get("tgl_lahir", ""), ident.get("tgl_periksa", ""))
    jk_str = {"L": "LAKI-LAKI", "P": "PEREMPUAN"}.get(ident.get("jk", ""), "-")

    with st.container(key=f"baris_pasien_{detail['id']}"):
        c_no, c_tgl, c_tengah, c_lok, c_sts = st.columns([0.45, 1.15, 6.2, 1.1, 1.2], vertical_alignment="top")

        # Kolom 1: No
        with c_no:
            st.markdown(f"<div class='ihc-teks-tengah'><b>{idx_urut}</b></div>", unsafe_allow_html=True)

        # Kolom 2: Tanggal
        with c_tgl:
            st.markdown(f"<div class='ihc-teks-tengah'>{_fmt_tgl_indo(ident.get('tgl_periksa', ''))}</div>", unsafe_allow_html=True)

        # Kolom 3: Deretan Tombol Atas + Biodata Titik Dua + Tombol Form Tindakan
        with c_tengah:
            # --- BARIS TOMBOL AKSI ATAS (Profil, Hasil Akhir, Selesai/Buka Final, Cetak) ---
            t1, t2, t3, t4, t5 = st.columns([1.05, 1.25, 1.45, 1.25, 0.95])
            with t1:
                if st.button("👤 Profil", key=f"act_prof_{detail['id']}", use_container_width=True, disabled=is_dihapus):
                    _buka_form_pasien(detail["id"], T.LANGKAH[0])
            with t2:
                if st.button("📋 Kesimpulan", key=f"act_kes_{detail['id']}", use_container_width=True, disabled=is_dihapus):
                    _buka_form_pasien(detail["id"], T.LANGKAH[5])
            with t3:
                if not is_dihapus:
                    if not is_final and BOLEH_FINAL:
                        if st.button("✅ Selesai Medis", key=f"act_fin_{detail['id']}", type="primary", use_container_width=True):
                            L.set_final(USER, [detail["id"]], True)
                            st.rerun()
                    elif is_final and BOLEH_BUKA:
                        if st.button("🔓 Buka Final", key=f"act_opn_{detail['id']}", use_container_width=True):
                            L.set_final(USER, [detail["id"]], False)
                            st.rerun()
                    else:
                        st.button("🔒 Final", key=f"act_lck_{detail['id']}", disabled=True, use_container_width=True)
            with t4:
                with st.popover("🖨️ Cetak", use_container_width=True):
                    fmt = st.radio(
                        "Format Dokumen",
                        ["PDF (.pdf)", "Word (.docx)", "Excel (.xlsx)"],
                        horizontal=True,
                        key=f"fmt_{detail['id']}",
                    )
                    if fmt == "Excel (.xlsx)":
                        nm_x = (ident.get("nama") or "pasien").strip().replace(" ", "_")
                        st.download_button(
                            "📊 Unduh Excel",
                            buat_template(d),
                            file_name=f"{nm_x}_MCU.xlsx",
                            mime=MIME_XLSX,
                            key=f"dlx_{detail['id']}",
                            use_container_width=True,
                        )
                    else:
                        tpl_pilih = st.multiselect(
                            "Template Perusahaan",
                            list(PERUSAHAAN),
                            default=list(PERUSAHAAN),
                            key=f"tpl_{detail['id']}",
                        )
                        if fmt == "PDF (.pdf)":
                            if st.button(
                                "👁️ Preview / Cetak PDF (Tab Baru)",
                                type="primary",
                                disabled=not tpl_pilih,
                                use_container_width=True,
                                key=f"prc_{detail['id']}",
                            ):
                                try:
                                    with st.spinner("Menyiapkan PDF di tab baru..."):
                                        masih_draft = not is_final
                                        nm_pdf, isi_pdf = gabung_pdf_bytes(d, tpl_pilih, watermark=masih_draft)
                                    L.catat_cetak(USER, [detail["id"]], tpl_pilih)
                                    _buka_pdf_tab_baru(isi_pdf)
                                    if masih_draft:
                                        st.warning(f"Tab baru dibuka (**{nm_pdf}** — masih ada watermark DRAFT).")
                                    else:
                                        st.success(f"Tab baru dibuka (**{nm_pdf}** — hasil final).")
                                except Exception as ex:
                                    st.error(str(ex))
                        else:
                            # Khusus Word (.docx)
                            if st.button(
                                "Siapkan Word",
                                type="primary",
                                disabled=not tpl_pilih,
                                use_container_width=True,
                                key=f"prc_doc_{detail['id']}",
                            ):
                                hasil_row = {}
                                try:
                                    with st.spinner("Menyiapkan dokumen..."):
                                        for k in tpl_pilih:
                                            nm, isi = buat_bytes(d, k)
                                            hasil_row[nm] = (isi, MIME_DOCX)
                                    L.catat_cetak(USER, [detail["id"]], tpl_pilih)
                                    st.session_state[f"cetak_row_{detail['id']}"] = hasil_row
                                except Exception as ex:
                                    st.error(str(ex))

                            for nm_f, (b_f, m_f) in st.session_state.get(f"cetak_row_{detail['id']}", {}).items():
                                st.download_button(
                                    f"📄 {nm_f}",
                                    b_f,
                                    file_name=nm_f,
                                    mime=m_f,
                                    key=f"dl_{detail['id']}_{nm_f}",
                                    use_container_width=True,
                                )

            with t5:
                if BOLEH_HAPUS:
                    if not is_dihapus:
                        if st.button("🗑️ Hapus", key=f"act_del_{detail['id']}", use_container_width=True):
                            L.hapus(USER, [detail["id"]])
                            st.rerun()
                    else:
                        if st.button("♻️ Pulih", key=f"act_rst_{detail['id']}", type="primary", use_container_width=True):
                            L.pulihkan(USER, [detail["id"]])
                            st.rerun()

            # --- BIODATA TITIK DUA SEJAJAR ---
            derajat_str = ks.get("derajat") or "-"
            kelaikan_str = f"Kategori {ks.get('kelaikan')}" if ks.get("kelaikan") else "-"
            st.markdown(f"""
            <table class="ihc-biodata">
              <tr><td>No Registrasi</td><td>: <b>#{detail['id']}</b></td></tr>
              <tr><td>No Rekam Medis</td><td>: <b>{ident.get('no_pendaftaran') or '-'}</b></td></tr>
              <tr><td>Nama Lengkap</td><td>: <b class="nama-besar">{ident.get('nama', '-')}</b> {umur_str}</td></tr>
              <tr><td>Jenis Kelamin</td><td>: {jk_str}</td></tr>
              <tr><td>Perusahaan</td><td>: {ident.get('perusahaan') or '-'}</td></tr>
              <tr><td>Jabatan / Unit</td><td>: {ident.get('jabatan') or '-'} ({ident.get('instalasi') or '-'})</td></tr>
              <tr><td>Dokter Pemeriksa</td><td>: {ident.get('dokter') or '-'}</td></tr>
              <tr><td>Hasil Kesimpulan</td><td>: Derajat <b>{derajat_str}</b> &bull; Kelaikan <b>{kelaikan_str}</b></td></tr>
            </table>
            """, unsafe_allow_html=True)

            # --- BARIS FORM TINDAKAN (LANGSUNG LOMPAT KE BAGIAN PEMERIKSAAN) ---
            if not is_dihapus:
                st.markdown("<div class='ihc-label-tindakan'>Form Tindakan :</div>", unsafe_allow_html=True)
                ft1, ft2, ft3, ft4 = st.columns(4)
                with ft1:
                    if st.button("🩺 Tanda Vital", key=f"ft_vit_{detail['id']}", use_container_width=True):
                        _buka_form_pasien(detail["id"], T.LANGKAH[1])
                with ft2:
                    if st.button("🩻 Pemeriksaan Fisik", key=f"ft_fis_{detail['id']}", use_container_width=True):
                        _buka_form_pasien(detail["id"], T.LANGKAH[2])
                with ft3:
                    if st.button("🧪 Laboratorium", key=f"ft_lab_{detail['id']}", use_container_width=True):
                        _buka_form_pasien(detail["id"], T.LANGKAH[3])
                with ft4:
                    if st.button("📈 Penunjang", key=f"ft_pnj_{detail['id']}", use_container_width=True):
                        _buka_form_pasien(detail["id"], T.LANGKAH[4])

        # Kolom 4: Lokasi
        with c_lok:
            st.markdown(f"<div class='ihc-teks-tengah'>{ident.get('lokasi_pemeriksaan') or ident.get('lokasi_kerja') or '-'}</div>", unsafe_allow_html=True)

        # Kolom 5: Status Medis
        with c_sts:
            if is_dihapus:
                st.markdown("<div class='ihc-teks-tengah'><span class='sts-merah'>Terhapus</span></div>", unsafe_allow_html=True)
            elif is_final:
                st.markdown("<div class='ihc-teks-tengah'><span class='sts-hijau'>Selesai Medis</span></div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='ihc-teks-tengah'><span class='sts-biru'>Proses / Draft</span></div>", unsafe_allow_html=True)
                