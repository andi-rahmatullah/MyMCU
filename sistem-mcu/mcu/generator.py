"""Generator laporan MCU dengan PDF Overlay (100% mirip formulir asli).
Sudah disinkronkan dengan seluruh field di halaman/form.py untuk:
- EP 1.pdf (Pertamina EP)
- Pertamina Hulu Mahakam.pdf (PHM - 4 halaman)
- PHR.pdf (FTW_F002 & F-003 - 4 halaman)

Panduan cepat geser koordinat:
- x makin besar  -> geser ke KANAN
- x makin kecil  -> geser ke KIRI
- y makin besar  -> geser ke BAWAH
- y makin kecil  -> geser ke ATAS
"""
from pathlib import Path
import re
import fitz  # pymupdf
from .konteks import bangun_konteks

FOLDER = Path(__file__).resolve().parent.parent          # Folder utama project
PERUSAHAAN = {
    "EP":  {"nama": "EP"},
    "PHM": {"nama": "PHM"},
    "PHR": {"nama": "PHR"},
}
TEMPLATE_EP = FOLDER / "templates" / "EP 1.pdf"          # Lokasi file template EP
TEMPLATE_PHM = FOLDER / "templates" / "Pertamina Hulu Mahakam.pdf"  # Lokasi file template PHM
TEMPLATE_PHR = FOLDER / "templates" / "PHR.pdf"          # Lokasi file template PHR
FOLDER_TTD = FOLDER / "assets" / "ttd"                   # Folder simpan PNG tanda tangan dokter


def _ambil(data: dict, jalur: str, default=""):
    """Ambil nilai bertingkat dari dict data mentah form, mis. 'visus.tk_kanan'."""
    cur = data or {}
    for k in jalur.split("."):                           # Pecah jalur berdasarkan titik '.'
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return default                               # Jika key tidak ada, kembalikan default
    return default if cur is None else cur


def _cari_file_ttd(nama_dokter: str) -> Path | None:
    """Cari file TTD dokter di assets/ttd/ (cocokkan nama persis maupun versi underscore)."""
    if not nama_dokter or not FOLDER_TTD.exists():
        return None
    nama_bersih = str(nama_dokter).strip()
    slug = re.sub(r"[^a-z0-9]+", "_", nama_bersih.lower()).strip("_")

    for ekstensi in (".png", ".jpg", ".jpeg"):
        k1 = FOLDER_TTD / f"{slug}{ekstensi}"
        if k1.exists():
            return k1
        k2 = FOLDER_TTD / f"{nama_bersih}{ekstensi}"
        if k2.exists():
            return k2
    return None


def _tempel_ttd(page, x, y, lebar, tinggi, nama_dokter: str):
    """Tempel gambar PNG tanda tangan dokter di kotak (x, y, lebar, tinggi)."""
    file_ttd = _cari_file_ttd(nama_dokter)
    if not file_ttd:
        return                                           # Jika file PNG belum ada, lewati tanpa error
    rect = fitz.Rect(x, y, x + lebar, y + tinggi)        # Area kotak gambar TTD
    page.insert_image(
        rect,
        filename=str(file_ttd),
        keep_proportion=True,                            # Agar tanda tangan tidak gepeng/melar
        overlay=True,                                    # Tempel di atas layer template PDF
    )


def _ringkas_penunjang_ep(data: dict) -> str:
    """Rangkai otomatis teks Pemeriksaan Tambahan EP 1 dari semua hasil penunjang."""
    def _label_tri(val):
        """Ubah True/False maupun teks 'Normal'/'Abnormal' menjadi label seragam."""
        if val is True:
            return "Normal"
        if val is False:
            return "Tidak Normal"
        s = str(val or "").strip().lower()
        if s in ("normal", "ya", "baik", "1", "true"):
            return "Normal"
        if s in ("tidak normal", "abnormal", "kelainan", "tidak", "0", "false"):
            return "Tidak Normal"
        return ""

    bagian = []                                          # Menampung potongan teks per pemeriksaan

    # 1. ECG / EKG
    ekg_sts = _label_tri(_ambil(data, "penunjang.ekg_ok", None))   # Status ECG (Normal/Tidak Normal)
    ekg_ket = str(_ambil(data, "penunjang.ekg", "")).strip()       # Keterangan teks ECG
    if ekg_sts or ekg_ket:
        isi = ekg_ket if (ekg_sts == "Tidak Normal" and ekg_ket) else (ekg_sts or ekg_ket)
        bagian.append(f"ECG ( {isi} )")

    # 2. Thoraks (Foto Thorax)
    th_sts = _label_tri(_ambil(data, "penunjang.thorax_ok", None)) # Status Foto Thorax
    th_ket = str(_ambil(data, "penunjang.thorax", "")).strip()     # Keterangan Foto Thorax
    if th_sts or th_ket:
        isi = th_ket if (th_sts == "Tidak Normal" and th_ket) else (th_sts or th_ket)
        bagian.append(f"Thoraks ( {isi} )")

    # 3. USG (Abdomen & Mammae digabung rapi dalam satu kurung)
    usg_list = []
    usg_abd_sts = _label_tri(_ambil(data, "penunjang.usg_ok", None)) # Status USG Abdomen
    usg_abd_ket = str(_ambil(data, "penunjang.usg", "")).strip()     # Keterangan USG Abdomen
    if usg_abd_sts or usg_abd_ket:
        isi = usg_abd_ket if (usg_abd_sts == "Tidak Normal" and usg_abd_ket) else (usg_abd_sts or usg_abd_ket)
        usg_list.append(f"Abdomen {isi}")

    usg_mam_sts = str(_ambil(data, "penunjang.usg_mammae_status", "")).strip() # Status USG Mammae
    usg_mam_ket = str(_ambil(data, "penunjang.usg_mammae_ket", "")).strip()    # Keterangan USG Mammae
    if usg_mam_sts and usg_mam_sts.lower() != "tidak dilakukan":
        isi = usg_mam_ket if (usg_mam_sts.lower() == "abnormal" and usg_mam_ket) else usg_mam_sts
        usg_list.append(f"Mammae {isi}")

    if usg_list:
        bagian.append(f"USG ( {', '.join(usg_list)} )")

    # 4. Treadmill
    tm_sts = _label_tri(_ambil(data, "penunjang.treadmill_ok", None)) # Status Treadmill
    tm_ket = str(_ambil(data, "penunjang.treadmill", "")).strip()     # Keterangan Treadmill
    if tm_sts or tm_ket:
        isi = tm_ket if (tm_sts == "Tidak Normal" and tm_ket) else (tm_sts or tm_ket)
        bagian.append(f"Treadmill ( {isi} )")

    # 5. Audiometri & Spirometri (jika ada kesimpulan)
    aud_ket = str(_ambil(data, "penunjang.audiometri.kesimpulan", "")).strip() # Kesimpulan Audiometri
    if aud_ket:
        bagian.append(f"Audiometri ( {aud_ket} )")

    spiro_ket = str(_ambil(data, "penunjang.spiro_kesimpulan", "")).strip()    # Kesimpulan Spirometri
    if spiro_ket:
        bagian.append(f"Spirometri ( {spiro_ket} )")

    # 6. Diagnosa Khusus lain (Pap Smear, Mammography, Colonoscopy)
    for nama, key_sts, key_ket in [
        ("Pap Smear", "penunjang.pap_smear_status", "penunjang.pap_smear_ket"),
        ("Mammography", "penunjang.mammography_status", "penunjang.mammography_ket"),
        ("Colonoscopy", "penunjang.colonoscopy_status", "penunjang.colonoscopy_ket"),
    ]:
        sts = str(_ambil(data, key_sts, "")).strip()
        ket = str(_ambil(data, key_ket, "")).strip()
        if sts and sts.lower() != "tidak dilakukan":
            isi = ket if (sts.lower() == "abnormal" and ket) else sts
            bagian.append(f"{nama} ( {isi} )")

    return ", ".join(bagian)                             # Gabungkan semua dengan koma


def _tulis(page, x, y, teks, size=8.5, bold=False):
    """Tempel teks di koordinat (x, y) pada halaman PDF."""
    if teks is None:
        return
    s = str(teks).strip()
    if not s:
        return
    font = "hebo" if bold else "helv"                    # hebo = Helvetica Bold, helv = biasa
    page.insert_text((x, y), s, fontsize=size, fontname=font, color=(0, 0, 0))


def _tulis_paragraf(page, x, y, lebar, tinggi, teks, size=8, bold=False, align=0):
    """Tempel teks paragraf yang otomatis turun baris (word wrap) di dalam kotak."""
    if teks is None:
        return
    s = str(teks).strip()
    if not s:
        return
    font = "hebo" if bold else "helv"
    rect = fitz.Rect(x, y, x + lebar, y + tinggi)        # Kotak batas: (kiri, atas, kanan, bawah)
    page.insert_textbox(
        rect,
        s,
        fontsize=size,
        fontname=font,
        color=(0, 0, 0),
        align=align,                                     # 0=rata kiri, 1=tengah, 2=kanan, 3=rata kiri-kanan
    )


def _gambar_ceklis(page, x, y, ukuran=9, tebal=1.4, warna=(0, 0, 0)):
    """Gambar tanda ceklis (✓) tajam memakai garis vektor — pasti muncul di semua PDF viewer."""
    p1 = (x - ukuran * 0.45, y - ukuran * 0.05)          # ujung kiri atas centang
    p2 = (x - ukuran * 0.10, y + ukuran * 0.35)          # sudut bawah centang
    p3 = (x + ukuran * 0.55, y - ukuran * 0.45)          # ujung kanan atas centang
    page.draw_line(p1, p2, color=warna, width=tebal)     # garis turun
    page.draw_line(p2, p3, color=warna, width=tebal)     # garis naik


def _coret_teks(page, x_awal, x_akhir, y, tebal=1.2, warna=(0, 0, 0)):
    """Gambar garis coretan horizontal dari x_awal ke x_akhir pada ketinggian y."""
    page.draw_line((x_awal, y), (x_akhir, y), color=warna, width=tebal)


def _tambah_watermark(doc, teks="DRAFT / SEMENTARA"):
    """Tempelkan watermark diagonal 45° transparan di setiap halaman PDF."""
    for page in doc:
        w, h = page.rect.width, page.rect.height
        titik = fitz.Point(w * 0.12, h * 0.65)
        page.insert_text(
            titik,
            teks,
            fontsize=54,
            fontname="hebo",
            color=(0.75, 0.75, 0.75),                    # abu-abu lembut
            morph=(titik, fitz.Matrix(45)),              # pengganti rotate=45 agar valid di PyMuPDF
            fill_opacity=0.35,                           # transparan agar teks asli tetap terbaca
            overlay=True,
        )


# EP PDF


def _buat_ep_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    """Generator PDF Overlay untuk EP 1.pdf (1 halaman)."""
    doc = fitz.open(str(TEMPLATE_EP))
    p = doc[0]                                           # Halaman 1 (EP hanya 1 halaman)

    # --- 1. DATA PEKERJA (Kolom Kiri: 1-5) ---
    _tulis(p, 166, 103, c.get("nama", ""), size=8.5)                # 1. Nama lengkap
    _tulis(p, 166, 115, c.get("tgl_lahir_panjang", ""), size=8.5)   # 2. Tanggal lahir
    jk = {"L": "Laki-laki", "P": "Perempuan"}.get(c.get("jk"), c.get("jk", ""))
    _tulis(p, 166, 129, jk, size=8.5)                               # 3. Jenis kelamin
    _tulis(p, 166, 141, c.get("perusahaan", ""), size=8.5)          # 4. Perusahaan
    _tulis(p, 166, 154, c.get("jabatan", ""), size=8.5)             # 5. Jabatan

    # --- DATA PEKERJA (Kolom Kanan: 6-10) ---
    _tulis(p, 407, 103, c.get("objek_pekerjaan", ""), size=8.5)     # 6. Objek pekerjaan
    _tulis(p, 407, 115, c.get("lama_pekerjaan", ""), size=8.5)      # 7. Lama pekerjaan
    _tulis(p, 407, 129, c.get("shift", ""), size=8.5)               # 8. Shift / non-shift
    _tulis(p, 407, 141, c.get("lokasi_kerja", ""), size=8.5)        # 9. Lokasi kerja
    _tulis(p, 407, 154, c.get("instalasi", ""), size=8.5)           # 10. Instalasi

    # --- 2. TANDA VITAL ---
    # Sistole & Diastole (hanya angka, tanpa '/' dan tanpa 'mmHg')
    td_raw = str(c.get("td", "")).replace("mmHg", "").replace("mmhg", "").strip()
    if "/" in td_raw:
        td_sis, td_dia = [x.strip() for x in td_raw.split("/", 1)]
    else:
        td_sis = str(_ambil(data, "vital.td1_sis") or c.get("td_sis", "")).strip()
        td_dia = str(_ambil(data, "vital.td1_dia") or c.get("td_dia", "")).strip()

    _tulis(p, 168, 201, td_sis, size=8.5)                           # Angka Sistole (sebelum '/')
    _tulis(p, 192, 201, td_dia, size=8.5)                           # Angka Diastole (sesudah '/')

    _tulis(p, 168, 213, c.get("nadi", ""), size=8.5)                # Nadi (x/mnt)
    _tulis(p, 168, 225, c.get("napas", ""), size=8.5)               # Freq Napas (x/mnt)
    _tulis(p, 168, 236, c.get("suhu", ""), size=8.5)                # Suhu tubuh (°C)
    _tulis(p, 168, 286, c.get("tb_bb_bmi", ""), size=8.5)           # TB / BB / BMI

    # Tanda umum kanan (Anemis, Icteric, Cyanotic, Gejala Mental EP)
    _tulis(p, 325, 200, _ambil(data, "vital.anemis"), size=8)       # Anemis (Ya/Tidak)
    _tulis(p, 325, 213, _ambil(data, "vital.icteric"), size=8)      # Icteric (Ya/Tidak)
    _tulis(p, 325, 225, _ambil(data, "vital.cyanotic"), size=8)     # Cyanotic (Ya/Tidak)
    _tulis(p, 325, 236, _ambil(data, "mental.gejala_ep"), size=7.5) # Gejala mental EP (kanan)

    # Diameter pupil (hanya angka, tanpa '/' dan tanpa 'mm')
    pup_raw = str(_ambil(data, "vital.pupil_diameter", "")).replace("mm", "").strip()
    if "/" in pup_raw:
        pup_kiri, pup_kanan = [x.strip() for x in pup_raw.split("/", 1)]
    else:
        pup_kiri, pup_kanan = pup_raw, ""

    _tulis(p, 215, 261, pup_kiri, size=8)                           # Diameter pupil kiri (sebelum '/')
    _tulis(p, 235, 261, pup_kanan, size=8)                          # Diameter pupil kanan (sesudah '/')

    # --- 3. HASIL PEMERIKSAAN (Tabel 1-6) ---
    x_normal = 332                                                  # Posisi X tengah kolom Normal
    x_kelainan = 378                                                # Posisi X tengah kolom Kelainan
    x_catatan = 405                                                 # Posisi X awal teks kolom Catatan Tambahan

    baris_ep = [
        ("visus",   340),  # 1. Fungsi Penglihatan (Visus)
        ("kardio",  357),  # 2. Fungsi Kardiovaskular (ECG)
        ("muskulo", 372),  # 3. Fungsi Muskuloskeletal
        ("neuro",   403),  # 4. Fungsi Neurologi
        ("rontgen", 431),  # 5. Foto Rontgen Thorax
        ("lab",     460),  # 6. Pemeriksaan Laboratorium
    ]
    for key, y in baris_ep:
        is_n = c.get(f"ep_{key}_n")                                 # True jika Normal
        is_k = c.get(f"ep_{key}_k")                                 # True jika Kelainan

        # Fallback khusus Visus agar ceklis No. 1 tetap muncul jika VOD/VOS/Buta Warna diisi
        if key == "visus" and not is_n and not is_k:
            vod = str(_ambil(data, "visus.tk_kanan") or "").strip()
            vos = str(_ambil(data, "visus.tk_kiri") or "").strip()
            buta = str(_ambil(data, "visus.buta_warna") or "").strip().lower()
            if vod or vos or buta:
                if buta in ("", "normal"):
                    is_n = True
                else:
                    is_k = True

        if is_n:
            _gambar_ceklis(p, x_normal, y - 3, ukuran=9)            # Centang kolom Normal
        if is_k:
            _gambar_ceklis(p, x_kelainan, y - 3, ukuran=9)          # Centang kolom Kelainan
        _tulis(p, x_catatan, y, c.get(f"ep_{key}_cat", ""), size=7.5) # Teks catatan tambahan

    # --- 4. CORET YANG TIDAK PERLU (x_awal, x_akhir, y) ---
    # Romberg Tes: "positif / negative"
    romberg = str(_ambil(data, "vital.romberg") or c.get("romberg", "")).strip().lower()
    if romberg in ("negatif", "negative", "-"):
        _coret_teks(p, 167, 194, 247)                               # Coret kata "positif"
    elif romberg in ("positif", "positive", "+"):
        _coret_teks(p, 200, 238, 247)                               # Coret kata "negative"

    # Pupil: "Midriasis / Miosis"
    pupil = str(_ambil(data, "vital.pupil_ukuran") or c.get("pupil", "")).strip().lower()
    if pupil == "miosis":
        _coret_teks(p, 167, 205, 271)                               # Coret kata "Midriasis"
    elif pupil == "midriasis":
        _coret_teks(p, 212, 240, 271)                               # Coret kata "Miosis"

    # Kesimpulan (coret baris yang TIDAK dipilih)
    if c.get("ep_r1"):
        _coret_teks(p, 52, 285, 633)                                # Coret kalimat no. 2
    elif c.get("ep_r2"):
        _coret_teks(p, 71, 255, 615)                                # Coret kalimat no. 1

    # --- 5. PEMERIKSAAN TAMBAHAN & DOKTER ---
    manual = str(_ambil(data, "kesimpulan.pemeriksaan_tambahan") or "").strip()
    if manual in ("", "-", "...", "…"):
        teks_tambahan = _ringkas_penunjang_ep(data)
    else:
        teks_tambahan = manual

    _tulis_paragraf(p, 71, 542, 460, 55, teks_tambahan, size=8)     # Pemeriksaan tambahan (otomatis wrap)
    _tulis(p, 122, 660, c.get("tgl_periksa_ringkas", ""), size=8.5) # Tanggal (samping "Balikpapan,")

    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p, 50, 662, 150, 80, dokter_ttd)                    # Gambar TTD dokter (tepat di atas nama)
    _tulis(p, 71, 725, dokter_ttd, size=8.5, bold=True)             # Nama Dokter Pemeriksa

    if watermark:
        _tambah_watermark(doc)

    hasil = doc.tobytes()
    doc.close()
    return hasil


# PHM PDF


def _buat_phm_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    """Generator PDF Overlay untuk Pertamina Hulu Mahakam.pdf (4 halaman)."""
    doc = fitz.open(str(TEMPLATE_PHM))

    # --- HALAMAN 1: IDENTITAS, MENTALIS, VITAL, VISUS ---
    p1 = doc[0]
    _tulis(p1, 230, 128, c.get("nama", ""), size=8.5)                # Nama pekerja
    _tulis(p1, 230, 142, c.get("lokasi_pemeriksaan", ""), size=8.5)  # Lokasi pemeriksaan
    _tulis(p1, 230, 155, c.get("no_pendaftaran", ""), size=8.5)      # No. pendaftaran
    _tulis(p1, 230, 168, c.get("tgl_periksa_panjang", ""), size=8.5) # Tanggal pemeriksaan

    # Status Mentalis 7 poin (Baik/Tidak Ada vs Tidak Baik/Ada)
    x_m_baik, x_m_tidak = 395, 455                                  # X kolom Normal vs Tidak Normal
    baris_mental = [
        ("mental.observasi",       225, "baik"),                    # 1. Observasi umum
        ("mental.emosi",           255, "tidak ada"),               # 2. Emosi
        ("mental.isi_fikiran",     288, "tidak ada"),               # 3. Isi fikiran
        ("mental.insight",         323, "normal"),                  # 4. Insight
        ("mental.persepsi",        352, "tidak ada"),               # 5. Persepsi
        ("mental.depersonalisasi", 380, "tidak ada"),               # 6. Depersonalisasi
        ("mental.orientasi",       415, "baik"),                    # 7. Orientasi
    ]
    for path, y, nilai_normal in baris_mental:
        val = str(_ambil(data, path, "")).strip().lower()
        if not val:
            continue
        if val == nilai_normal:
            _gambar_ceklis(p1, x_m_baik, y - 2, ukuran=8)           # Centang kolom Normal
        else:
            _gambar_ceklis(p1, x_m_tidak, y - 2, ukuran=8)          # Centang kolom Tidak Normal

    _tulis(p1, 235, 462, _ambil(data, "mental.psikologis_kelainan"), size=7.5) # Keterangan psikologis abnormal

    # Tanda Vital
    _tulis(p1, 169, 499, c.get("kesadaran", ""), size=8)            # Kesadaran
    _tulis(p1, 169, 512, f"{c.get('td_sis', '')}/{c.get('td_dia', '')}", size=8) # Tekanan darah
    _tulis(p1, 169, 526, c.get("nadi", ""), size=8)                 # Nadi istirahat
    _tulis(p1, 310, 532, c.get("napas", ""), size=8)                # Pernafasan
    _tulis(p1, 310, 505, c.get("suhu", ""), size=8)                 # Suhu
    _tulis(p1, 448, 499, c.get("bb", ""), size=8)                   # Berat badan
    _tulis(p1, 448, 512, c.get("tb", ""), size=8)                   # Tinggi badan
    _tulis(p1, 448, 526, c.get("bmi", ""), size=8)                  # BMI
    _tulis(p1, 448, 539, c.get("lingkar_perut", ""), size=8)        # Lingkar perut

    # Visus ringkas kanan bawah hal. 1
    _tulis(p1, 400, 620, _ambil(data, "visus.tk_kanan"), size=7.5)  # VOD
    _tulis(p1, 400, 631, _ambil(data, "visus.tk_kiri"), size=7.5)   # VOS
    _tulis(p1, 400, 642, _ambil(data, "visus.buta_warna"), size=7.5)# Tes buta warna

    # --- HALAMAN 3: LAB, SPIROMETRI & AUDIOMETRI ---
    p3 = doc[2]
    _tulis(p3, 120, 120, _ambil(data, "lab.darah.led"), size=7.5)       # LED
    _tulis(p3, 120, 165, _ambil(data, "lab.urin.albumin"), size=7.5)    # Albumin urin
    _tulis(p3, 415, 290, _ambil(data, "lab.imun.kehamilan"), size=7.5)  # Tes kehamilan

    # Audiometri 500–8000 Hz (AD = telinga kanan, AS = telinga kiri)
    x_audio = [345, 368, 395, 425, 450, 478, 505]
    frek = ["500", "1000", "2000", "3000", "4000", "6000", "8000"]
    for i, fr in enumerate(frek):
        _tulis(p3, x_audio[i], 355, _ambil(data, f"penunjang.audiometri.ad.{fr}"), size=7.5) # AD
        _tulis(p3, x_audio[i], 368, _ambil(data, f"penunjang.audiometri.as.{fr}"), size=7.5) # AS

    # Spirometri (%)
    _tulis(p3, 215, 340, _ambil(data, "penunjang.spiro.vc"), size=7.5)      # VC
    _tulis(p3, 215, 410, _ambil(data, "penunjang.spiro.fvc"), size=7.5)     # FVC
    _tulis(p3, 215, 425, _ambil(data, "penunjang.spiro.fev1"), size=7.5)    # FEV1
    _tulis(p3, 215, 440, _ambil(data, "penunjang.spiro.fev1fvc"), size=7.5) # FEV1/FVC

    # --- HALAMAN 4: DERAJAT KESEHATAN & DOKTER ---
    p4 = doc[3]
    derajat = str(_ambil(data, "kesimpulan.derajat") or c.get("derajat_kesehatan", "")).strip().upper()
    y_derajat_phm = {
        "P1": 118, "P2": 140, "P3": 160, "P4": 180,
        "P5": 203, "P6": 226, "P7": 245,
    }
    if derajat in y_derajat_phm:
        _gambar_ceklis(p4, 107, y_derajat_phm[derajat], ukuran=9)    # Centang P1-P7

    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p4, 400, 580, 110, 80, dokter_ttd)                  # Gambar TTD dokter PHM (di atas nama)
    _tulis(p4, 400, 650, dokter_ttd, size=8.5, bold=True)           # Nama Dokter Pemeriksa

    if watermark:
        _tambah_watermark(doc)

    hasil = doc.tobytes()
    doc.close()
    return hasil


def _buat_phr_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    """Generator PDF Overlay untuk Formulir PHR (FTW_F002 & F-003, 4 halaman)."""
    doc = fitz.open(str(TEMPLATE_PHR))

    # --- HALAMAN 1: PEMERIKSAAN FISIK, TANDA VITAL & VISUS ---
    p1 = doc[0]
    _tulis(p1, 100, 62, c.get("nama", ""), size=8.5)                # Nama
    _tulis(p1, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)   # Tgl. Lahir

    # Tanda Vital (baris kotak atas hal. 1)
    _tulis(p1, 60, 148, c.get("tb", ""), size=8)                    # Tinggi Badan
    _tulis(p1, 112, 148, c.get("bb", ""), size=8)                   # Berat Badan
    _tulis(p1, 165, 148, c.get("lingkar_perut", ""), size=8)        # Lingkar Perut
    _tulis(p1, 215, 148, c.get("bmi", ""), size=8)                  # BMI
    _tulis(p1, 265, 148, c.get("td", f"{c.get('td_sis', '')}/{c.get('td_dia', '')}"), size=8) # Tekanan Darah
    _tulis(p1, 325, 148, c.get("nadi", ""), size=8)                 # Denyut Nadi
    _tulis(p1, 378, 148, c.get("napas", ""), size=8)                # Respirasi
    _tulis(p1, 428, 148, c.get("suhu", ""), size=8)                 # Suhu
    _tulis(p1, 488, 148, _ambil(data, "penunjang.skor_kv_jakarta") or c.get("skor_kardio", ""), size=8) # Skor KV Jakarta

    # Visus Lengkap
    _tulis(p1, 78, 222, _ambil(data, "visus.tk_kanan"), size=7.5)       # Tanpa koreksi - Kanan
    _tulis(p1, 118, 222, _ambil(data, "visus.tk_kiri"), size=7.5)       # Tanpa koreksi - Kiri
    _tulis(p1, 158, 222, _ambil(data, "visus.tk_keduanya"), size=7.5)   # Tanpa koreksi - Kedua mata
    _tulis(p1, 200, 222, _ambil(data, "visus.dk_kanan"), size=7.5)      # Dengan koreksi - Kanan
    _tulis(p1, 240, 222, _ambil(data, "visus.dk_kiri"), size=7.5)       # Dengan koreksi - Kiri
    _tulis(p1, 280, 222, _ambil(data, "visus.dk_keduanya"), size=7.5)   # Dengan koreksi - Kedua mata
    _tulis(p1, 325, 222, _ambil(data, "visus.depth"), size=7.5)         # Depth perception
    _tulis(p1, 375, 218, _ambil(data, "visus.tonometri_od"), size=7.5)  # Tonometri OD
    _tulis(p1, 375, 232, _ambil(data, "visus.tonometri_os"), size=7.5)  # Tonometri OS
    _tulis(p1, 425, 222, _ambil(data, "visus.buta_warna"), size=7.5)    # Tes buta warna
    _tulis(p1, 485, 218, _ambil(data, "visus.lapang_od"), size=7.5)     # Lapang pandang OD
    _tulis(p1, 485, 232, _ambil(data, "visus.lapang_os"), size=7.5)     # Lapang pandang OS

    # --- HALAMAN 2: UJI LABORATORIUM & DIAGNOSA KHUSUS ---
    p2 = doc[1]
    _tulis(p2, 100, 62, c.get("nama", ""), size=8.5)                # Nama
    _tulis(p2, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)   # Tgl. Lahir

    x_phr_n, x_phr_a, x_phr_td, x_phr_ket = 235, 280, 325, 365      # Normal | Abnormal | Tidak Dilakukan | Penjelasan
    baris_diag_phr = [
        ("penunjang.pap_smear_status",   "penunjang.pap_smear_ket",   420), # Pap Smear
        ("penunjang.mammography_status", "penunjang.mammography_ket", 442), # Mammography
        ("penunjang.usg_mammae_status",  "penunjang.usg_mammae_ket",  464), # USG Mammae
        ("penunjang.colonoscopy_status", "penunjang.colonoscopy_ket", 508), # Colonoscopy
    ]
    for path_sts, path_ket, y in baris_diag_phr:
        sts = str(_ambil(data, path_sts, "")).strip().lower()
        if sts == "normal":
            _gambar_ceklis(p2, x_phr_n, y, ukuran=8)
        elif sts == "abnormal":
            _gambar_ceklis(p2, x_phr_a, y, ukuran=8)
        elif sts == "tidak dilakukan":
            _gambar_ceklis(p2, x_phr_td, y, ukuran=8)
        _tulis(p2, x_phr_ket, y + 2, _ambil(data, path_ket), size=7.5)

    # --- HALAMAN 3: KESIMPULAN (DERAJAT KESEHATAN P1-P7 & KELAIKAN) ---
    p3 = doc[2]
    _tulis(p3, 100, 62, c.get("nama", ""), size=8.5)                # Nama
    _tulis(p3, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)   # Tgl. Lahir

    derajat = str(_ambil(data, "kesimpulan.derajat") or c.get("derajat_kesehatan", "")).strip().upper()
    y_derajat = {
        "P1": 152, "P2": 168, "P3": 184, "P4": 200,
        "P5": 216, "P6": 232, "P7": 248,
    }
    if derajat in y_derajat:
        _gambar_ceklis(p3, 55, y_derajat[derajat], ukuran=9)        # Centang P1-P7

    # Wajib Kacamata / Alat Bantu Dengar
    if str(_ambil(data, "kesimpulan.pakai_kacamata")).lower() == "ya":
        _gambar_ceklis(p3, 55, 588, ukuran=8)                       # Harus menggunakan kacamata
    if str(_ambil(data, "kesimpulan.pakai_alat_dengar")).lower() == "ya":
        _gambar_ceklis(p3, 55, 608, ukuran=8)                       # Harus menggunakan alat bantu dengar

    # Catatan / Saran baris 1-4
    saran = _ambil(data, "kesimpulan.saran", []) or []
    if isinstance(saran, str):
        saran = [s.strip() for s in saran.splitlines() if s.strip()]
    for idx, teks in enumerate(saran[:4]):
        _tulis(p3, 85, 392 + idx * 14, teks, size=7.5)              # Jarak antar baris = 14 px

    _tulis(p3, 70, 710, _ambil(data, "identitas.provider_nama"), size=8) # Nama provider
    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p3, 200, 647, 150, 60, dokter_ttd)                  # Gambar TTD dokter PHR hal. 3
    _tulis(p3, 215, 710, dokter_ttd, size=8.5, bold=True)           # Nama dokter pemeriksa
    _tulis(p3, 455, 710, _ambil(data, "kesimpulan.tgl_ttd") or c.get("tgl_periksa_ringkas", ""), size=8.5) # Tanggal

    # --- HALAMAN 4: RESUME EVALUASI KELAIKAN KERJA (F-003) ---
    p4 = doc[3]
    _tulis(p4, 150, 96, c.get("nama", ""), size=8.5)                # Nama
    _tulis(p4, 150, 110, c.get("tgl_lahir_panjang", ""), size=8.5)  # Tanggal lahir
    jk = {"L": "Laki-laki", "P": "Perempuan"}.get(c.get("jk"), c.get("jk", ""))
    _tulis(p4, 410, 110, jk, size=8.5)                              # Jenis kelamin
    _tulis(p4, 150, 126, c.get("perusahaan", ""), size=8.5)         # Nama perusahaan
    _tulis(p4, 410, 126, c.get("lokasi_kerja", ""), size=8.5)       # Lokasi kerja
    _tulis(p4, 150, 140, c.get("jabatan", ""), size=8.5)            # Pekerjaan / jabatan
    _tulis(p4, 150, 156, c.get("tgl_periksa_panjang", ""), size=8.5)# Tanggal pemeriksaan MCU
    _tulis(p4, 410, 156, _ambil(data, "identitas.tgl_follow_up"), size=8.5) # Tanggal follow up

    # Matriks (Lama / Baru)
    matriks = _ambil(data, "identitas.matriks")
    if "Lama" in matriks:
        _gambar_ceklis(p4, 345, 96, ukuran=8)                       # Matriks: Lama (ver. FFD)
    elif "Baru" in matriks:
        _gambar_ceklis(p4, 435, 96, ukuran=8)                       # Matriks: Baru (ver. RTW)

    # Type Pekerjaan (Office / Field)
    tipe_kerja = _ambil(data, "identitas.type_pekerjaan")
    if "Office" in tipe_kerja:
        _gambar_ceklis(p4, 345, 140, ukuran=8)                      # Office Workers
    elif "Field" in tipe_kerja:
        _gambar_ceklis(p4, 435, 140, ukuran=8)                      # Field Workers

    _tulis(p4, 70, 560, _ambil(data, "kesimpulan.rekomendasi_lain"), size=7.5) # Rekomendasi tindak lanjut

    # Blok Dokter & Provider (F-003)
    _tempel_ttd(p4, 70, 600, 110, 45, dokter_ttd)                   # Gambar TTD dokter PHR hal. 4 (F-003)
    _tulis(p4, 70, 650, dokter_ttd, size=8.5, bold=True)            # Nama dokter
    _tulis(p4, 415, 650, _ambil(data, "kesimpulan.tgl_ttd") or c.get("tgl_periksa_ringkas", ""), size=8.5) # Tanggal
    _tulis(p4, 70, 690, _ambil(data, "identitas.provider_nama"), size=8)     # Nama provider
    _tulis(p4, 235, 690, _ambil(data, "identitas.provider_alamat"), size=7.5)# Alamat provider
    _tulis(p4, 415, 690, _ambil(data, "identitas.provider_telp"), size=8)    # No. telp provider

    if watermark:
        _tambah_watermark(doc)

    hasil = doc.tobytes()
    doc.close()
    return hasil


def buat_pdf_bytes(data, kode, watermark: bool = False):
    """Hasilkan PDF langsung di memori. Jika watermark=True, diberi stempel DRAFT."""
    c = bangun_konteks(data)                                        # Bangun konteks turunan dari data form
    if kode == "EP":
        isi = _buat_ep_pdf(c, data, watermark=watermark)
    elif kode == "PHM":
        isi = _buat_phm_pdf(c, data, watermark=watermark)
    elif kode == "PHR":
        isi = _buat_phr_pdf(c, data, watermark=watermark)
    else:
        raise ValueError(f"Kode tidak dikenal: {kode}")

    nama = (data.get("identitas", {}).get("nama", "pasien") or "pasien").strip().replace(" ", "_")
    label = "_DRAFT" if watermark else ""
    return f"{nama}_{kode}{label}.pdf", isi


def buat_bytes(data, kode):
    """Fungsi sementara agar import di halaman/data.py tidak error."""
    return buat_pdf_bytes(data, kode)


def gabung_pdf_bytes(data, daftar_kode, watermark: bool = False):
    """Gabungkan beberapa template (misal ['EP', 'PHM', 'PHR']) menjadi 1 file PDF."""
    doc_gabung = fitz.open()
    for kode in daftar_kode:
        _, isi_pdf = buat_pdf_bytes(data, kode, watermark=watermark)
        doc_satuan = fitz.open(stream=isi_pdf, filetype="pdf")
        doc_gabung.insert_pdf(doc_satuan)
        doc_satuan.close()

    hasil = doc_gabung.tobytes()
    doc_gabung.close()

    nama = (data.get("identitas", {}).get("nama", "pasien") or "pasien").strip().replace(" ", "_")
    label_kode = "_".join(daftar_kode)
    label_draft = "_DRAFT" if watermark else ""
    return f"{nama}_{label_kode}{label_draft}.pdf", hasil