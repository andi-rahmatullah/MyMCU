"""Halaman Form Input MCU: 6 langkah pengisian data, simpan draf, selesai (final), & cetak PDF.
Satu form terstandar untuk semua track: EP 1, Pertamina Hulu Mahakam (PHM), PHR (FTW_F002 / F-003), & track tambahan.
"""
import io
from pathlib import Path

import streamlit as st

from mcu import layanan as L, tampilan as T
from mcu.excel import baca_excel
from mcu.konteks import FISIK, FREKUENSI, hitung_bmi
from mcu.mesin_form import MesinForm
from mcu.skema import DERAJAT, KELAIKAN, RISIKO_EP

# =========================================================
# 1. INISIALISASI STATUS HALAMAN & MESIN FORM
# =========================================================
FOLDER = Path(__file__).resolve().parent.parent
FOLDER_TTD = FOLDER / "assets" / "ttd"
USER = st.session_state["user"]
REC = st.session_state.get("rec")
DISABLED = bool(REC and REC["status"] == "final")
BOLEH_BUAT = L.boleh(USER, "buat")
BOLEH_FINAL = L.boleh(USER, "final")


def _muat_daftar_dokter() -> dict:
    """Bangun daftar dropdown dokter dari daftar bawaan + semua file PNG/JPG di assets/ttd/."""
    daftar = {
        "Dr. Tri Suji Wati": "Dr. Tri Suji Wati",
        "Dr. Joko Yustono": "Dr. Joko Yustono",
        "Dr. Sandramudi": "Dr. Sandramudi",
    }
    if FOLDER_TTD.exists():
        for f in sorted(FOLDER_TTD.iterdir()):
            if f.suffix.lower() in (".png", ".jpg", ".jpeg"):
                nama_file = f.stem.replace("_", " ").title()
                if nama_file and nama_file not in daftar:
                    daftar[nama_file] = nama_file
    return daftar


DAFTAR_DOKTER = _muat_daftar_dokter()

if "_muat" not in st.session_state and "identitas.nama" not in st.session_state and "_draf" in st.session_state:
    st.session_state["_muat"] = st.session_state["_draf"]

F = MesinForm(disabled=DISABLED)


def _gulir_ke_atas():
    st.session_state["_ke_atas"] = True


def _grid_teks(items, n=3):
    for i in range(0, len(items), n):
        for kol, it in zip(st.columns(n), items[i:i + n]):
            with kol:
                F.teks(it[0], it[1], *it[2:])


# =========================================================
# 2. LANGKAH 1: DATA PASIEN & AKSI AWAL (EP, PHM, PHR F-003)
# =========================================================
def _baris_aksi_awal():
    """Dua tombol berdampingan: 1. Impor Excel (popover) & 2. Kosongkan form."""
    c_kiri, c_kanan = st.columns(2, vertical_alignment="center")

    with c_kiri:
        with st.popover("📥 Input dari Excel (.xlsx)", use_container_width=True):
            st.caption("Unggah file Excel berformat **Report MCU Pertamina** atau **Template Input MCU**.")
            ex = st.file_uploader("Pilih file Excel (.xlsx)", type="xlsx", key="excel_up")

            if ex is not None:
                _mode = st.radio(
                    "Teks selain 'Normal' pada fisik/penunjang dibaca sebagai:",
                    ["Belum dinilai (dokter yang menilai)", "Tidak normal"],
                    key="mode_temuan",
                )
                try:
                    rows, info = baca_excel(
                        io.BytesIO(ex.getvalue()),
                        temuan_tidak_normal=(_mode == "Tidak normal"),
                    )
                    if info and rows:
                        st.success(f"{len(rows)} pasien terbaca dari sheet '{info['sheet']}'.")

                        def _label(r):
                            i = r["data"].get("identitas", {})
                            return f"Baris {r['baris']} — {i.get('nama', '(tanpa nama)')}" + (
                                f" ({i['no_pendaftaran']})" if i.get("no_pendaftaran") else ""
                            )

                        pilih_baris = st.selectbox("Pilih pasien", range(len(rows)), format_func=lambda n: _label(rows[n]))
                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("Isi form", type="primary", use_container_width=True):
                                st.session_state["_muat"] = rows[pilih_baris]["data"]
                                st.session_state.pop("rec", None)
                                st.rerun()
                        with b2:
                            if BOLEH_BUAT and st.button(f"Simpan semua ({len(rows)})", use_container_width=True):
                                ok = 0
                                for r in rows:
                                    d = r["data"]
                                    if d.get("identitas", {}).get("nama") and d["identitas"].get("tgl_periksa") and not L.cek_duplikat(USER, d):
                                        L.simpan_pemeriksaan(USER, d)
                                        ok += 1
                                st.success(f"{ok} pasien disimpan sebagai DRAFT.")
                    elif info:
                        st.warning(f"Sheet '{info['sheet']}' tidak berisi baris pasien.")
                except Exception as e:
                    st.error(f"Excel tidak bisa dibaca: {e}")

    with c_kanan:
        if st.button("🗑️ Kosongkan form", use_container_width=True, disabled=DISABLED):
            st.session_state["_muat"] = {}
            st.session_state.pop("rec", None)
            st.session_state.pop("_draf", None)
            st.rerun()


def langkah_1_pasien():
    with st.container(key="langkah_1"):
        st.markdown(T.kepala_kartu("pasien", "Data Pasien", "Identitas pasien, pekerjaan, dan info provider (EP, PHM & PHR).", 1), unsafe_allow_html=True)

        _baris_aksi_awal()

        st.subheader("Identitas & Pekerjaan")
        c1, c2, c3 = st.columns(3)
        with c1:
            F.teks("Nama lengkap *", "identitas.nama")
            F.tanggal("Tanggal lahir", "identitas.tgl_lahir")
            F.pilih("Jenis kelamin", "identitas.jk", {"L": "Laki-laki", "P": "Perempuan"})
            F.teks("No. pendaftaran", "identitas.no_pendaftaran")
        with c2:
            F.teks("Perusahaan", "identitas.perusahaan")
            F.teks("Jabatan / Pekerjaan", "identitas.jabatan")
            F.teks("Objek pekerjaan", "identitas.objek_pekerjaan")
            F.teks("Lama pekerjaan", "identitas.lama_pekerjaan")
        with c3:
            F.pilih("Shift / non-shift", "identitas.shift", {"Shift": "Shift", "Non-shift": "Non-shift"}, default_kosong=True)
            F.teks("Lokasi kerja", "identitas.lokasi_kerja")
            F.pilih("Instalasi", "identitas.instalasi", {"Onshore": "Onshore", "Offshore": "Offshore"}, default_kosong=True)
            F.pilih("Type Pekerjaan (PHR F-003)", "identitas.type_pekerjaan", {"Office Workers": "Office Workers", "Field Workers": "Field Workers"}, default_kosong=True)

        st.subheader("Informasi Pemeriksaan & Provider (PHR F-003)")
        c1, c2, c3 = st.columns(3)
        with c1:
            F.tanggal("Tanggal pemeriksaan *", "identitas.tgl_periksa")
            F.tanggal("Tanggal Follow Up (PHR)", "identitas.tgl_follow_up")
            F.teks("Lokasi pemeriksaan", "identitas.lokasi_pemeriksaan")
        with c2:
            F.pilih("Dokter pemeriksa", "identitas.dokter", DAFTAR_DOKTER, default_kosong=True)
            F.pilih(
                "Matriks (PHR F-003)",
                "identitas.matriks",
                {"Lama (ver. FFD)": "Lama (ver. FFD)", "Baru (ver. RTW PHR-WKR)": "Baru (ver. RTW PHR-WKR)"},
                default_kosong=True,
            )
            F.pilih(
                "Prosedur Pemeriksaan (PHR F-003)",
                "identitas.prosedur",
                {
                    "Pre-employment": "Sebelum Bekerja (Pre-employment)",
                    "Periodic": "Pemeriksaan Berkala (Periodic)",
                    "Khusus": "Pemeriksaan Khusus (Job Transfer/For Cause/RTW)",
                    "Surveillance": "Pemeriksaan Specific: Surveillance",
                    "Lainnya": "Lainnya: Pelatihan/Seminar",
                },
                default_kosong=True,
            )
        with c3:
            F.teks("Nama Provider / Klinik", "identitas.provider_nama")
            F.teks("Alamat Provider", "identitas.provider_alamat")
            F.teks("No. Telp Provider", "identitas.provider_telp")


# =========================================================
# 3. LANGKAH 2: TANDA VITAL, STATUS MENTALIS & VISUS
# =========================================================
def langkah_2_vital():
    with st.container(key="langkah_2"):
        st.markdown(
            T.kepala_kartu("vital", "Tanda Vital, Mentalis & Visus", "Kesadaran, tekanan darah, antropometri, status mentalis (PHM/EP), dan visus (PHR).", 2),
            unsafe_allow_html=True,
        )

        st.subheader("Kesadaran & Tekanan Darah")
        c1, c2 = st.columns(2)
        with c1:
            F.teks("Kesadaran (GCS)", "vital.kesadaran", "Compos mentis")
        with c2:
            F.pilih("Status Mental (Ringkas)", "mental.status", {"Normal": "Normal", "Tidak Normal": "Tidak Normal"})

        for idx in (1, 2, 3):
            ct1, ct2 = st.columns(2)
            with ct1:
                F.teks(f"Tekanan Darah {idx} — Sistolik (mmHg)", f"vital.td{idx}_sis")
            with ct2:
                F.teks(f"Tekanan Darah {idx} — Diastolik (mmHg)", f"vital.td{idx}_dia")

        st.subheader("Tanda Vital & Antropometri")
        _grid_teks([
            ("Saturasi Oksigen (%)", "vital.spo2"),
            ("Nadi Istirahat (x/mnt)", "vital.nadi"),
            ("Irama Nadi", "vital.irama_nadi", "Reguler"),
            ("Pernafasan (x/mnt)", "vital.napas"),
            ("Suhu (°C)", "vital.suhu"),
            ("Lingkar Perut / Pinggang (cm)", "vital.lingkar_perut"),
        ], n=3)

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            F.teks("Tinggi Badan (cm)", "vital.tb")
        with c2:
            F.teks("Berat Badan (kg)", "vital.bb")
        with c3:
            F.pilih("Standar BMI", "vital.bmi_standar", {"Asia Pasifik": "Asia Pasifik", "WHO": "WHO"})
        with c4:
            st.text_input(
                "BMI (kg/m²)",
                value=hitung_bmi(st.session_state.get("vital.bb"), st.session_state.get("vital.tb")),
                disabled=True,
                help="Dihitung otomatis dari tinggi dan berat badan.",
            )

        c1, c2 = st.columns(2)
        with c1:
            F.teks("Status Gizi", "vital.status_gizi")
        with c2:
            F.teks("Berat Badan Ideal (kg)", "vital.bbi", placeholder="mis. 55.0 - 65.0")

        st.subheader("Tanda Umum & Neurologis Dasar (EP 1)")
        c1, c2, c3 = st.columns(3)
        with c1:
            F.pilih("Anemis", "vital.anemis", {"Tidak": "Tidak", "Ya": "Ya"}, default_kosong=True)
            F.pilih("Icteric", "vital.icteric", {"Tidak": "Tidak", "Ya": "Ya"}, default_kosong=True)
            F.pilih("Cyanotic", "vital.cyanotic", {"Tidak": "Tidak", "Ya": "Ya"}, default_kosong=True)
        with c2:
            F.pilih("Romberg Tes", "vital.romberg", {"Negatif": "Negatif", "Positif": "Positif"}, default_kosong=True)
            F.teks("Diameter Pupil (mm)", "vital.pupil_diameter")
        with c3:
            F.pilih("Pupil (Midriasis / Miosis)", "vital.pupil_ukuran", {"Normal / Isokor": "Normal / Isokor", "Midriasis": "Midriasis", "Miosis": "Miosis"}, default_kosong=True)
            F.pilih("Refleks Cahaya Langsung", "vital.pupil_refleks", {"Normal (+/+)": "Normal (+/+)", "Menurun": "Menurun", "Tidak Ada (-/-)": "Tidak Ada (-/-)"}, default_kosong=True)

        st.subheader("Status Mentalis (PHM) & Gejala Psikis (EP)")
        c1, c2 = st.columns(2)
        with c1:
            F.pilih("1. Observasi Umum (Kooperatif, sikap, penampilan)", "mental.observasi", {"Baik": "Baik", "Tidak Baik": "Tidak Baik"})
            F.pilih("2. Emosi (Depresi, maniak, cemas, marah)", "mental.emosi", {"Tidak Ada": "Tidak Ada", "Ada": "Ada"})
            F.pilih("3. Isi Fikiran (Delusi, obsesi, fobia, dll.)", "mental.isi_fikiran", {"Tidak Ada": "Tidak Ada", "Ada": "Ada"})
            F.pilih("4. Insight", "mental.insight", {"Normal": "Normal", "Tidak Normal": "Tidak Normal"})
        with c2:
            F.pilih("5. Persepsi (Ilusi, halusinasi, fiksasi)", "mental.persepsi", {"Tidak Ada": "Tidak Ada", "Ada": "Ada"})
            F.pilih("6. Depersonalisasi", "mental.depersonalisasi", {"Tidak Ada": "Tidak Ada", "Ada": "Ada"})
            F.pilih("7. Orientasi (Waktu, lokasi, tempat, orang)", "mental.orientasi", {"Baik": "Baik", "Tidak Baik": "Tidak Baik"})
            F.teks("Gejala yang dilingkari (EP)", "mental.gejala_ep", placeholder="mis. Cemas, Sulit tidur (kosong jika tidak ada)")
        F.area("Kondisi Psikologis — Kelainan (PHM)", "mental.psikologis_kelainan", placeholder="Tulis jika tidak normal")

        st.subheader("Pemeriksaan Visus & Mata (PHR & PHM)")
        _grid_teks([
            ("Tanpa Koreksi — Kanan (VOD)", "visus.tk_kanan"),
            ("Tanpa Koreksi — Kiri (VOS)", "visus.tk_kiri"),
            ("Tanpa Koreksi — Kedua Mata", "visus.tk_keduanya"),
            ("Dengan Koreksi — Kanan", "visus.dk_kanan"),
            ("Dengan Koreksi — Kiri", "visus.dk_kiri"),
            ("Dengan Koreksi — Kedua Mata", "visus.dk_keduanya"),
            ("Depth Perception", "visus.depth"),
            ("Tonometri OD", "visus.tonometri_od"),
            ("Tonometri OS", "visus.tonometri_os"),
            ("Lapang Pandang OD", "visus.lapang_od"),
            ("Lapang Pandang OS", "visus.lapang_os"),
            ("Tes Buta Warna", "visus.buta_warna", "Normal"),
        ], n=3)

        st.subheader("Nilai Cardiovaskuler")
        c1, c2, c3, c4 = st.columns([2, 1, 2, 1])
        with c1:
            F.teks("Cardio Awal", "vital.cardio_awal")
        with c2:
            F.teks("Skor Awal", "vital.cardio_awal_skor")
        with c3:
            F.teks("Cardio Perubahan", "vital.cardio_perubahan")
        with c4:
            F.teks("Skor Perubahan", "vital.cardio_perubahan_skor")


# =========================================================
# 4. LANGKAH 3: PEMERIKSAAN FISIK (EP, PHM & PHR FTW_F002)
# =========================================================
def langkah_3_fisik():
    with st.container(key="langkah_3"):
        st.markdown(
            T.kepala_kartu("fisik", "Pemeriksaan Fisik", "Hasil pemeriksaan fisik umum, sistem organ, KGB, genitalia, & neurologi.", 3),
            unsafe_allow_html=True,
        )

        st.subheader("Kepala, Mata, Leher & Gigi Mulut")
        _grid_teks([
            ("Kepala", "fisik.kepala.ket", "Normal"),
            ("Mata (Fisik)", "fisik.mata.ket", "Normal"),
            ("Gigi & Mulut", "fisik.gigi_mulut.ket", "Normal"),
            ("Kelenjar Thyroid (Leher)", "fisik.thyroid.ket", "Normal"),
            ("Payudara / Mammae", "fisik.mammae.ket", "Normal"),
        ], n=3)

        st.subheader("Pemeriksaan THT")
        c1, c2 = st.columns(2)
        with c1:
            F.teks("Anamnesa THT", "fisik.tht_anamnesa", "Tidak Ada Keluhan")
            F.teks("Telinga Kanan", "fisik.telinga_kanan.ket", "Normal")
            F.teks("Telinga Kiri", "fisik.telinga_kiri.ket", "Normal")
            F.teks("Hidung", "fisik.hidung.ket", "Normal")
        with c2:
            F.teks("Tenggorokan / Pharynx", "fisik.pharynx.ket", "Normal")
            F.teks("Tonsil", "fisik.tonsil.ket", "Normal")
            F.teks("Kesimpulan THT", "fisik.tht_kesimpulan", "Normal")
            F.area("Saran THT", "fisik.tht_saran", "Tidak Ada")

        st.subheader("Thorax, Pernafasan & Jantung")
        c1, c2 = st.columns(2)
        with c1:
            F.teks("Inspeksi / Bentuk Dada", "fisik.inspeksi_thorax.ket", "Gerak Dada Simetris")
            F.teks("Perkusi Thorax", "fisik.perkusi_thorax.ket", "Sonor Diseluruh Lapang Paru")
            F.teks("Auskultasi Thorax / Paru", "fisik.paru.ket", "Suara Nafas Vesikuler +/+")
            F.teks("Ronchi", "fisik.ronchi.ket", "-/-")
        with c2:
            F.teks("Wheezing", "fisik.wheezing.ket", "-/-")
            F.teks("Ictus Cordis", "fisik.ictus_cordis.ket", "Tidak Terlihat, Tidak Teraba")
            F.teks("Batas Jantung", "fisik.batas_jantung.ket", "Dalam Batas Normal")
            F.teks("Cor (Auskultasi / Jantung)", "fisik.jantung.ket", "BJ I-II reguler, murmur -, gallop -")

        st.subheader("Abdomen, Pencernaan & Perkemihan")
        _grid_teks([
            ("Inspeksi Abdomen", "fisik.inspeksi_abdomen.ket", "Normal"),
            ("Auskultasi / Bising Usus", "fisik.bising_usus.ket", "Bising Usus Normal"),
            ("Nyeri Tekan", "fisik.nyeri_tekan.ket", "Tidak Ada"),
            ("Nyeri Lepas", "fisik.nyeri_lepas.ket", "Tidak Ada"),
            ("Hepar", "fisik.hepar.ket", "Tidak Teraba Pembesaran"),
            ("Lien", "fisik.lien.ket", "Tidak Teraba Pembesaran"),
            ("Ascites", "fisik.ascites.ket", "Tidak Ada"),
            ("Tumor Abdomen", "fisik.tumor.ket", "Tidak Ada"),
            ("Ginjal", "fisik.ginjal.ket", "Normal"),
            ("Ballotement", "fisik.ballotement.ket", "Tidak Ada"),
            ("Nyeri Ketok CVA", "fisik.nyeri_ketok_cva.ket", "-/-"),
            ("Sistem Perkemihan (PHR)", "fisik.perkemihan.ket", "Normal"),
            ("Sistem Pencernaan (PHR)", "fisik.pencernaan.ket", "Normal"),
            ("Haemorhoid", "fisik.haemorhoid.ket", "Tidak Ada"),
            ("Hernia", "fisik.hernia.ket", "Tidak Ada"),
        ], n=3)

        st.subheader("Ekstremitas, Muskuloskeletal & Neurologis")
        _grid_teks([
            ("Ekstremitas Atas", "fisik.ekstremitas_atas.ket", "Dalam Batas Normal"),
            ("Ekstremitas Bawah", "fisik.ekstremitas_bawah.ket", "Dalam Batas Normal"),
            ("Tulang Belakang", "fisik.tulang_belakang.ket", "Tidak Tampak Kelainan"),
            ("Reflex Fisiologis", "fisik.refleks_fisiologis.ket", "Normal"),
            ("Reflex Patologis", "fisik.refleks_patologis.ket", "Tidak Ada"),
            ("Lasseque / Kerniq", "fisik.lasseque_kerniq.ket", "Negatif (-/-)"),
            ("Motorik / Sensorik (EP/PHR)", "fisik.motorik.ket", "Normal"),
            ("Keseimbangan (PHR)", "fisik.keseimbangan.ket", "Normal"),
            ("Vascular Perifer", "fisik.vascular_perifer.ket", "Dalam Batas Normal"),
        ], n=3)

        st.subheader("Sistem Kelenjar Getah Bening (KGB)")
        _grid_teks([
            ("KGB Leher", "fisik.kgb_leher.ket", "Tidak Teraba Pembesaran KGB"),
            ("KGB Axilla", "fisik.kgb_axilla.ket", "Tidak Teraba Pembesaran KGB"),
            ("KGB Inguinal", "fisik.kgb_inguinal.ket", "Tidak Teraba Pembesaran KGB"),
        ], n=3)

        st.subheader("Kulit, Rectal & Genitalia (PHM)")
        _grid_teks([
            ("Kulit", "fisik.kulit.ket", "Normal"),
            ("Rectal Toucher / Anus", "fisik.colok_dubur.ket", "Tidak diperiksa"),
            ("Genitalia Laki-laki", "fisik.genitalia_l.ket", "Normal / Tidak diperiksa"),
            ("Genitalia Perempuan", "fisik.genitalia_p.ket", "Normal / Tidak diperiksa"),
        ], n=2)

        st.subheader("Kesimpulan Pemeriksaan Fisik")
        c1, c2 = st.columns(2)
        with c1:
            F.area("Kesimpulan Pemeriksaan Fisik", "fisik.kesimpulan_fisik")
        with c2:
            F.area("Pemeriksaan Fisik Lainnya", "fisik.fisik_lainnya")
        F.teks("Dokter Pemeriksa Fisik", "fisik.dokter_pemeriksa")


# =========================================================
# 5. LANGKAH 4: LABORATORIUM (STANDAR LAB IHC, PHM & PHR)
# =========================================================
def langkah_4_laboratorium():
    with st.container(key="langkah_4"):
        st.markdown(
            T.kepala_kartu(
                "lab",
                "Laboratorium",
                "Urinalisa, feses, hematologi, kimia darah, faal hati/ginjal, lipid, imunologi, & narkoba.",
                4,
            ),
            unsafe_allow_html=True,
        )

        F.tri("Penilaian laboratorium secara keseluruhan", "lab.ok")
        F.ket_bersyarat("Keterangan laboratorium (temuan abnormal)", "lab.ok", "lab.ket")

        tab_urin, tab_feses, tab_hema, tab_kimia, tab_imun = st.tabs([
            "💧 Urinalisa",
            "🔬 Feses / Tinja",
            "🩸 Hematologi",
            "🧪 Kimia & Faal",
            "🛡️ Imunologi & Narkoba",
        ])

        with tab_urin:
            st.subheader("Urinalisa (Makroskopis, Kimia & Sedimen)")
            _grid_teks([
                ("Warna (Color)", "lab.urin.warna"),
                ("Kejernihan (Clarity)", "lab.urin.kejernihan"),
                ("RBC Information (/LPB)", "lab.urin.rbc_info"),
                ("Berat Jenis (Specific Gravity)", "lab.urin.bj"),
                ("Reaksi / pH", "lab.urin.ph"),
                ("Leukosit Esterase", "lab.urin.leukosit_esterase"),
                ("Nitrit", "lab.urin.nitrit"),
                ("Protein (mg/dL)", "lab.urin.protein"),
                ("Glukosa / Reduksi Urin (mg/dL)", "lab.urin.glukosa"),
                ("Albumin Urin (PHM)", "lab.urin.albumin"),
                ("Keton (mg/dL)", "lab.urin.keton"),
                ("Urobilinogen (mg/dL)", "lab.urin.urobilinogen"),
                ("Bilirubin Urin (mg/dL)", "lab.urin.bilirubin"),
                ("Mikroalbumin (mg/L)", "lab.urin.mikroalbumin"),
                ("Sedimen Leukosit / LU (/uL)", "lab.urin.sed_leukosit"),
                ("Sedimen Eritrosit / EU (mg/dL)", "lab.urin.sed_eritrosit"),
                ("Silinder / Casts (/LPK)", "lab.urin.silinder"),
                ("Sel Epitel (/LPB)", "lab.urin.epitel"),
                ("Kristal (/LPK)", "lab.urin.kristal"),
                ("Bakteri (/LPB)", "lab.urin.bakteri"),
                ("Jamur Urin (/LPK)", "lab.urin.jamur"),
                ("Lain-lain (/LPK)", "lab.urin.lainnya"),
            ], n=3)

        with tab_feses:
            st.subheader("Pemeriksaan Tinja Lengkap (Feses)")
            _grid_teks([
                ("Warna Tinja", "lab.feses.warna"),
                ("Konsistensi", "lab.feses.konsistensi"),
                ("Lendir (Mucus)", "lab.feses.lendir"),
                ("Eritrosit Tinja (RBC)", "lab.feses.eritrosit"),
                ("Leukosit Tinja (WBC)", "lab.feses.leukosit"),
                ("Amoeba Tinja", "lab.feses.amoeba"),
                ("Telur Cacing", "lab.feses.telur_cacing"),
                ("Ascaris lumbricoides", "lab.feses.ascaris"),
            ], n=2)

        with tab_hema:
            st.subheader("Hematologi & Golongan Darah")
            _grid_teks([
                ("Hemoglobin (g/dL)", "lab.darah.hb"),
                ("Eritrosit (10⁶/uL)", "lab.darah.eritrosit"),
                ("Hematokrit (%)", "lab.darah.ht"),
                ("Leukosit (10³/uL)", "lab.darah.leukosit"),
                ("Trombosit (10³/uL)", "lab.darah.trombosit"),
                ("LED (mm/jam) [PHM]", "lab.darah.led"),
                ("MCV (fL)", "lab.darah.mcv"),
                ("MCH (pg)", "lab.darah.mch"),
                ("MCHC (g/dL)", "lab.darah.mchc"),
                ("Golongan Darah", "lab.darah.gol_darah"),
            ], n=3)

            st.subheader("Hitung Jenis Leukosit (%)")
            _grid_teks([
                ("Basofil (%)", "lab.darah.basofil"),
                ("Eosinofil (%)", "lab.darah.eosinofil"),
                ("Neutrofil Segmen (%)", "lab.darah.segmen"),
                ("Limfosit (%)", "lab.darah.limfosit"),
                ("Monosit (%)", "lab.darah.monosit"),
            ], n=3)

            st.subheader("Hitung Jenis Leukosit Absolut (10³/uL)")
            _grid_teks([
                ("Basofil Total", "lab.darah.basofil_abs"),
                ("Eosinofil Total", "lab.darah.eosinofil_abs"),
                ("Limfosit Total", "lab.darah.limfosit_abs"),
                ("Monosit Total", "lab.darah.monosit_abs"),
                ("Neutrofil Total", "lab.darah.neutrofil_abs"),
            ], n=3)

        with tab_kimia:
            st.subheader("Kimia Darah (Glukosa)")
            _grid_teks([
                ("Glukosa Puasa (mg/dL)", "lab.kimia.gdp"),
                ("Glukosa 2 Jam PP (mg/dL)", "lab.kimia.gd2pp"),
                ("HbA1c (%)", "lab.kimia.hba1c"),
            ], n=3)

            st.subheader("Faal Ginjal (Renal Function)")
            _grid_teks([
                ("Kreatinin (mg/dL)", "lab.kimia.kreatinin"),
                ("Ureum / Urea (mg/dL)", "lab.kimia.ureum"),
                ("Asam Urat (mg/dL)", "lab.kimia.asam_urat"),
            ], n=3)

            st.subheader("Faal Hati (Liver Function)")
            _grid_teks([
                ("AST / SGOT (U/L)", "lab.kimia.sgot"),
                ("ALT / SGPT (U/L)", "lab.kimia.sgpt"),
                ("Bilirubin Total (mg/dL)", "lab.kimia.bil_total"),
                ("Bilirubin Direk (mg/dL)", "lab.kimia.bil_direk"),
                ("Bilirubin Indirek (mg/dL)", "lab.kimia.bil_indirek"),
                ("Kolinesterase (U/L)", "lab.kimia.kolinesterase"),
                ("Alkali Fosfatase (U/L)", "lab.kimia.alp"),
                ("Gamma GT / GGT (U/L)", "lab.kimia.ggt"),
                ("Protein Total (g/dL)", "lab.kimia.protein_total"),
                ("Albumin (g/dL)", "lab.kimia.albumin"),
            ], n=3)

            st.subheader("Profil Lipid (Lipid Profile)")
            _grid_teks([
                ("Trigliserida (mg/dL)", "lab.kimia.tg"),
                ("Kolesterol Total (mg/dL)", "lab.kimia.chol"),
                ("HDL Kolesterol (mg/dL)", "lab.kimia.hdl"),
                ("LDL Kolesterol (mg/dL)", "lab.kimia.ldl"),
            ], n=4)

        with tab_imun:
            st.subheader("Imunologi & Kehamilan")
            _grid_teks([
                ("HBsAg (COI)", "lab.imun.hbsag"),
                ("Anti-HBs (mIU/mL)", "lab.imun.anti_hbs"),
                ("Tes Kehamilan (PHM)", "lab.imun.kehamilan"),
            ], n=3)

            st.subheader("Drug Test (Tes Narkoba)")
            _grid_teks([
                ("Amphetamine", "lab.narkoba.amphetamine"),
                ("THC / Marijuana (Cannabis)", "lab.narkoba.thc"),
                ("Morphine / Opiates", "lab.narkoba.morphine"),
                ("Benzodiazepines", "lab.narkoba.benzo"),
                ("Methamphetamine", "lab.narkoba.meth"),
                ("Cocaine", "lab.narkoba.cocaine"),
            ], n=3)


# =========================================================
# 6. LANGKAH 5: PENUNJANG (EP, PHM & PHR FTW_F002)
# =========================================================
def langkah_5_penunjang():
    with st.container(key="langkah_5"):
        st.markdown(T.kepala_kartu("penunjang", "Pemeriksaan Penunjang", "Radiologi, EKG, audiometri, spirometri, kebugaran, dan diagnosa khusus (PHR).", 5), unsafe_allow_html=True)

        st.subheader("Radiologi & Kardiologi")
        c1, c2 = st.columns(2)
        with c1:
            F.tri("Foto thorax (X-Ray Dada)", "penunjang.thorax_ok")
            F.area("Hasil foto thorax", "penunjang.thorax")
            F.tri("USG Abdomen", "penunjang.usg_ok")
            F.area("Hasil USG", "penunjang.usg")
        with c2:
            F.tri("EKG", "penunjang.ekg_ok")
            F.area("Hasil EKG", "penunjang.ekg")
            F.tri("Treadmill Test", "penunjang.treadmill_ok")
            F.area("Hasil Treadmill", "penunjang.treadmill")

        st.subheader("Diagnosa Khusus Tambahan (PHR FTW_F002)")
        c1, c2 = st.columns(2)
        with c1:
            F.pilih("Pap Smear", "penunjang.pap_smear_status", {"Tidak Dilakukan": "Tidak Dilakukan", "Normal": "Normal", "Abnormal": "Abnormal"})
            F.teks("Keterangan Pap Smear", "penunjang.pap_smear_ket")
            F.pilih("Mammography", "penunjang.mammography_status", {"Tidak Dilakukan": "Tidak Dilakukan", "Normal": "Normal", "Abnormal": "Abnormal"})
            F.teks("Keterangan Mammography", "penunjang.mammography_ket")
        with c2:
            F.pilih("USG Mammae", "penunjang.usg_mammae_status", {"Tidak Dilakukan": "Tidak Dilakukan", "Normal": "Normal", "Abnormal": "Abnormal"})
            F.teks("Keterangan USG Mammae", "penunjang.usg_mammae_ket")
            F.pilih("Colonoscopy", "penunjang.colonoscopy_status", {"Tidak Dilakukan": "Tidak Dilakukan", "Normal": "Normal", "Abnormal": "Abnormal"})
            F.teks("Keterangan Colonoscopy", "penunjang.colonoscopy_ket")

        st.subheader("Audiometri (dB)")
        st.caption("Baris atas telinga kanan (AD), baris bawah telinga kiri (AS), per frekuensi Hz.")
        cols = st.columns(len(FREKUENSI))
        for i, fr in enumerate(FREKUENSI):
            with cols[i]:
                F.teks(f"AD {fr}", f"penunjang.audiometri.ad.{fr}")
                F.teks(f"AS {fr}", f"penunjang.audiometri.as.{fr}")
        F.teks("Kesimpulan audiometri", "penunjang.audiometri.kesimpulan")

        st.subheader("Spirometri")
        cols = st.columns(5)
        for i, (k, lbl) in enumerate({"vc": "VC (%)", "fvc": "FVC (%)", "fev1": "FEV1 (%)", "fev1fvc": "FEV1/FVC (%)"}.items()):
            with cols[i]:
                F.teks(lbl, f"penunjang.spiro.{k}")
        with cols[4]:
            F.teks("Kesimpulan spirometri", "penunjang.spiro_kesimpulan")

        st.subheader("Kebugaran & Risiko Kardiovaskular")
        c = st.columns(5)
        with c[0]:
            F.teks("Metode kebugaran", "penunjang.kebugaran_metode")
        with c[1]:
            F.teks("Metode lain", "penunjang.kebugaran_metode_lain")
        with c[2]:
            F.teks("Hasil kebugaran", "penunjang.kebugaran_hasil")
        with c[3]:
            F.teks("Framingham", "penunjang.framingham")
        with c[4]:
            F.teks("Skor KV Jakarta", "penunjang.skor_kv_jakarta")


# =========================================================
# 7. LANGKAH 6: KESIMPULAN DOKTER (EP, PHM & PHR)
# =========================================================
def langkah_6_kesimpulan_input():
    with st.container(key="langkah_6"):
        st.markdown(
            T.kepala_kartu("kesimpulan", "Kesimpulan Dokter", "Keputusan klinis, derajat kesehatan, kelaikan kerja, & masa berlaku.", 6),
            unsafe_allow_html=True,
        )

        st.info("Bagian ini keputusan dokter. Aplikasi tidak mengisinya otomatis.")
        c1, c2, c3 = st.columns(3)
        with c1:
            F.pilih("Derajat kesehatan (PHM/PHR)", "kesimpulan.derajat", DERAJAT)
        with c2:
            F.pilih("Kelaikan kerja (PHM/PHR)", "kesimpulan.kelaikan", KELAIKAN)
        with c3:
            F.pilih("Risiko (EP 1)", "kesimpulan.ep_risiko", RISIKO_EP)

        st.subheader("Rincian Kelaikan & Catatan Tambahan (PHR FTW_F002 & F-003)")
        c1, c2, c3 = st.columns(3)
        with c1:
            F.pilih(
                "Masa Berlaku Kelaikan",
                "kesimpulan.masa_berlaku",
                {"1 bulan": "1 bulan", "3 bulan": "3 bulan", "6 bulan": "6 bulan", "12 bulan": "12 bulan"},
                default_kosong=True,
            )
            F.teks("Evaluasi Sementara setelah (PHR)", "kesimpulan.evaluasi_sementara", placeholder="mis. 2 minggu / 1 bulan")
        with c2:
            F.pilih("Harus Menggunakan Kacamata?", "kesimpulan.pakai_kacamata", {"Tidak": "Tidak", "Ya": "Ya"}, default_kosong=True)
            F.pilih("Harus Menggunakan Alat Bantu Dengar?", "kesimpulan.pakai_alat_dengar", {"Tidak": "Tidak", "Ya": "Ya"}, default_kosong=True)
        with c3:
            F.pilih("Dokter Penandatangan (jika berbeda)", "kesimpulan.dokter_ttd", DAFTAR_DOKTER, default_kosong=True)
            F.tanggal("Tanggal Tanda Tangan", "kesimpulan.tgl_ttd")

        st.caption("Satu butir per baris pada kotak di bawah (nomor 1–4 pada PHR akan diambil otomatis dari baris).")
        c1, c2 = st.columns(2)
        with c1:
            F.daftar("Penjelasan kelainan", "kesimpulan.penjelasan_kelainan")
            F.daftar("Catatan / saran kelaikan (1–4)", "kesimpulan.saran")
            F.daftar("Jenis batasan pekerjaan (jika penyesuaian, 1–4)", "kesimpulan.batasan_pekerjaan")
        with c2:
            F.daftar("Pemeriksaan khusus", "kesimpulan.pemeriksaan_khusus")
            F.daftar("Penunjang lain", "kesimpulan.penunjang_lain")
            F.area("Rekomendasi lainnya / tindak lanjut (PHR)", "kesimpulan.rekomendasi_lain")
        F.area("Pemeriksaan tambahan (EP 1) — kosong = garis titik-titik", "kesimpulan.pemeriksaan_tambahan")

        st.session_state["_tempat_tombol_akhir"] = st.empty()


def langkah_6_tombol_aksi(data, masalah, peringatan, id_rec, yakin):
    with st.session_state["_tempat_tombol_akhir"].container():
        st.divider()
        for m in masalah:
            st.error(m)
        for w in peringatan:
            st.warning(w)
        if not masalah and not peringatan:
            st.success("Semua data wajib dan penilaian klinis sudah lengkap.")

        b1, b2 = st.columns(2)

        with b1:
            if st.button(
                "💾 Simpan",
                disabled=bool(masalah) or DISABLED or not yakin or not BOLEH_BUAT,
                use_container_width=True,
                help="Simpan perubahan ke database (status tetap Draft).",
            ):
                try:
                    r = L.simpan_pemeriksaan(USER, data, id=id_rec)
                    st.session_state["rec"] = {"id": r["id"], "status": r["status"]}
                    st.success(f"Data pemeriksaan #{r['id']} tersimpan. Silakan ke menu Data Pasien untuk mencetak.")
                except L.Gagal as e:
                    st.error(str(e))

        with b2:
            if st.button(
                "✅ Selesai",
                type="primary",
                disabled=bool(masalah) or DISABLED or not yakin or not BOLEH_FINAL,
                use_container_width=True,
                help="Selesaikan pemeriksaan (Final) dan buka daftar Data Pasien." if BOLEH_FINAL else "Hanya dokter/admin yang dapat menyelesaikan.",
            ):
                try:
                    r = L.simpan_pemeriksaan(USER, data, id=id_rec)
                    L.set_final(USER, [r["id"]], True)
                    st.session_state["rec"] = {"id": r["id"], "status": "final"}
                    st.switch_page("halaman/data.py")
                except L.Gagal as e:
                    st.error(str(e))


# =========================================================
# 8. EKSEKUSI UTAMA HALAMAN FORMULIR
# =========================================================
h1, h2 = st.columns([5, 1.4], vertical_alignment="center")
h1.markdown(
    T.judul_halaman("PEMERIKSAAN / MEDICAL CHECK-UP", "Input Trak Medical Check-Up",
                    "Lengkapi data pemeriksaan pasien dengan teliti dan akurat."),
    unsafe_allow_html=True,
)
with h2:
    st.page_link("halaman/data.py", label="Lihat Riwayat", icon=":material/history:")

if REC:
    st.info(
        f"Membuka pemeriksaan tersimpan **#{REC['id']}** — status **{REC['status'].upper()}**."
        + (" Data FINAL hanya bisa dibaca; minta dokter/admin membuka kembali di halaman Data Pasien." if DISABLED else "")
    )

with st.container(key="kartu_stepper"):
    with st.container(key="langkah"):
        st.radio("Langkah", T.LANGKAH, key="langkah_pilih", horizontal=True, label_visibility="collapsed", on_change=_gulir_ke_atas)

AKTIF = T.LANGKAH.index(st.session_state["langkah_pilih"]) + 1
st.markdown(T.css_langkah(AKTIF), unsafe_allow_html=True)

if st.session_state.pop("_ke_atas", False):
    st.iframe("<script>const m=window.parent.document.querySelector('[data-testid=\"stMain\"]');if(m){m.scrollTo({top:0})}</script>", height=1)

kol_form, kol_info = st.columns([2.15, 1], gap="large")

with kol_form:
    with st.container(key="kartu_form"):
        langkah_1_pasien()
        langkah_2_vital()
        langkah_3_fisik()
        langkah_4_laboratorium()
        langkah_5_penunjang()
        langkah_6_kesimpulan_input()

        data = F.kumpulkan()
        ident = data["identitas"]
        masalah = []
        if not ident["nama"].strip():
            masalah.append("Nama pasien belum diisi.")
        if not ident["tgl_periksa"]:
            masalah.append("Tanggal pemeriksaan belum diisi.")

        belum = [
            k for k in FISIK
            if isinstance(data.get("fisik", {}).get(k), dict)
            and data["fisik"][k].get("ok") is None
            and not str(data["fisik"][k].get("ket", "")).strip()
        ]

        peringatan = []
        if belum:
            peringatan.append(f"{len(belum)} butir pemeriksaan fisik belum dinilai.")
        if not data["kesimpulan"].get("derajat"):
            peringatan.append("Derajat kesehatan (P1-P7) belum dipilih.")
        if data["kesimpulan"].get("kelaikan") is None:
            peringatan.append("Kelaikan kerja belum dipilih.")

        id_rec = REC["id"] if REC else None
        dup = L.cek_duplikat(USER, data, id_rec) if not masalah else []
        yakin = True
        if dup:
            st.warning("Sudah ada pemeriksaan dengan No. RM dan tanggal yang sama: #" + ", #".join(map(str, dup)))
            yakin = st.checkbox("Saya yakin ini data yang berbeda", key="yakin_dup")

        langkah_6_tombol_aksi(data, masalah, peringatan, id_rec, yakin)


with kol_info:
    _rec = st.session_state.get("rec")
    with st.container(key="kartu_info"):
        st.markdown(T.kartu_info_html(data, _rec, masalah + peringatan), unsafe_allow_html=True)
    with st.container(key="kartu_jadwal"):
        st.markdown(T.kartu_jadwal_html(data), unsafe_allow_html=True)

st.session_state["_draf"] = data
st.session_state.pop("_muat", None)