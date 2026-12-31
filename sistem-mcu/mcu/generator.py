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

FOLDER = Path(__file__).resolve().parent.parent
PERUSAHAAN = {
    "EP":  {"nama": "EP"},
    "PHM": {"nama": "PHM"},
    "PHR": {"nama": "PHR"},
}
TEMPLATE_EP = FOLDER / "templates" / "EP 1.pdf"
TEMPLATE_PHM = FOLDER / "templates" / "Pertamina Hulu Mahakam.pdf"
TEMPLATE_PHR = FOLDER / "templates" / "PHR.pdf"
FOLDER_TTD = FOLDER / "assets" / "ttd"


def _ambil(data: dict, jalur: str, default=""):
    """Ambil nilai bertingkat dari dict data mentah form, mis. 'visus.tk_kanan'."""
    cur = data or {}
    for k in jalur.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return default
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
        return
    rect = fitz.Rect(x, y, x + lebar, y + tinggi)
    page.insert_image(
        rect,
        filename=str(file_ttd),
        keep_proportion=True,
        overlay=True,
    )


def _label_tri(val):
    """Ubah True/False maupun teks 'Normal'/'Abnormal' menjadi 'Normal'/'Tidak Normal'/''."""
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


def _status_dari_ket(data: dict, jalur: str):
    """Tentukan status Normal (True) / Tidak Normal (False) dari dict fisik maupun teks."""
    item = _ambil(data, jalur, None)
    if isinstance(item, dict):
        ok = item.get("ok")
        ket = str(item.get("ket") or "").strip()
        if ok is not None:
            return ok
        low = ket.lower()
    else:
        low = str(item or "").strip().lower()
    if not low:
        return None
    if any(k in low for k in ("normal", "tidak ada", "dalam batas normal", "dbn", "-/-", "negatif", "simetris", "sonor", "vesikuler")):
        if "tidak normal" in low or "abnormal" in low:
            return False
        return True
    return False


def _ringkas_penunjang_ep(data: dict) -> str:
    """Rangkai otomatis teks Pemeriksaan Tambahan EP 1 dari semua hasil penunjang."""
    bagian = []

    ekg_sts = _label_tri(_ambil(data, "penunjang.ekg_ok", None))
    ekg_ket = str(_ambil(data, "penunjang.ekg", "")).strip()
    if ekg_sts or ekg_ket:
        isi = ekg_ket if (ekg_sts == "Tidak Normal" and ekg_ket) else (ekg_sts or ekg_ket)
        bagian.append(f"ECG ( {isi} )")

    th_sts = _label_tri(_ambil(data, "penunjang.thorax_ok", None))
    th_ket = str(_ambil(data, "penunjang.thorax", "")).strip()
    if th_sts or th_ket:
        isi = th_ket if (th_sts == "Tidak Normal" and th_ket) else (th_sts or th_ket)
        bagian.append(f"Thoraks ( {isi} )")

    usg_list = []
    usg_abd_sts = _label_tri(_ambil(data, "penunjang.usg_ok", None))
    usg_abd_ket = str(_ambil(data, "penunjang.usg", "")).strip()
    if usg_abd_sts or usg_abd_ket:
        isi = usg_abd_ket if (usg_abd_sts == "Tidak Normal" and usg_abd_ket) else (usg_abd_sts or usg_abd_ket)
        usg_list.append(f"Abdomen {isi}")

    usg_mam_sts = str(_ambil(data, "penunjang.usg_mammae_status", "")).strip()
    usg_mam_ket = str(_ambil(data, "penunjang.usg_mammae_ket", "")).strip()
    if usg_mam_sts and usg_mam_sts.lower() != "tidak dilakukan":
        isi = usg_mam_ket if (usg_mam_sts.lower() == "abnormal" and usg_mam_ket) else usg_mam_sts
        usg_list.append(f"Mammae {isi}")

    if usg_list:
        bagian.append(f"USG ( {', '.join(usg_list)} )")

    tm_sts = _label_tri(_ambil(data, "penunjang.treadmill_ok", None))
    tm_ket = str(_ambil(data, "penunjang.treadmill", "")).strip()
    if tm_sts or tm_ket:
        isi = tm_ket if (tm_sts == "Tidak Normal" and tm_ket) else (tm_sts or tm_ket)
        bagian.append(f"Treadmill ( {isi} )")

    aud_ket = str(_ambil(data, "penunjang.audiometri.kesimpulan", "")).strip()
    if aud_ket:
        bagian.append(f"Audiometri ( {aud_ket} )")

    spiro_ket = str(_ambil(data, "penunjang.spiro_kesimpulan", "")).strip()
    if spiro_ket:
        bagian.append(f"Spirometri ( {spiro_ket} )")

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

    return ", ".join(bagian)


def _tulis(page, x, y, teks, size=8.5, bold=False):
    if teks is None:
        return
    s = str(teks).strip()
    if not s:
        return
    font = "hebo" if bold else "helv"
    page.insert_text((x, y), s, fontsize=size, fontname=font, color=(0, 0, 0))


def _tulis_paragraf(page, x, y, lebar, tinggi, teks, size=8, bold=False, align=0):
    if teks is None:
        return
    s = str(teks).strip()
    if not s:
        return
    font = "hebo" if bold else "helv"
    rect = fitz.Rect(x, y, x + lebar, y + tinggi)
    page.insert_textbox(
        rect,
        s,
        fontsize=size,
        fontname=font,
        color=(0, 0, 0),
        align=align,
    )


def _gambar_ceklis(page, x, y, ukuran=9, tebal=1.4, warna=(0, 0, 0)):
    p1 = (x - ukuran * 0.45, y - ukuran * 0.05)
    p2 = (x - ukuran * 0.10, y + ukuran * 0.35)
    p3 = (x + ukuran * 0.55, y - ukuran * 0.45)
    page.draw_line(p1, p2, color=warna, width=tebal)
    page.draw_line(p2, p3, color=warna, width=tebal)


def _coret_teks(page, x_awal, x_akhir, y, tebal=1.2, warna=(0, 0, 0)):
    page.draw_line((x_awal, y), (x_akhir, y), color=warna, width=tebal)


def _tambah_watermark(doc, teks="DRAFT / SEMENTARA"):
    for page in doc:
        w, h = page.rect.width, page.rect.height
        titik = fitz.Point(w * 0.12, h * 0.65)
        page.insert_text(
            titik,
            teks,
            fontsize=54,
            fontname="hebo",
            color=(0.75, 0.75, 0.75),
            morph=(titik, fitz.Matrix(45)),
            fill_opacity=0.35,
            overlay=True,
        )


# =========================================================
# 1. EP PDF
# =========================================================
def _buat_ep_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    doc = fitz.open(str(TEMPLATE_EP))
    p = doc[0]

    # Data pekerja kiri
    _tulis(p, 166, 103, c.get("nama", ""), size=8.5)
    _tulis(p, 166, 115, c.get("tgl_lahir_panjang", ""), size=8.5)
    jk = {"L": "Laki-laki", "P": "Perempuan"}.get(c.get("jk"), c.get("jk", ""))
    _tulis(p, 166, 129, jk, size=8.5)
    _tulis(p, 166, 141, c.get("perusahaan", ""), size=8.5)
    _tulis(p, 166, 154, c.get("jabatan", ""), size=8.5)

    # Data pekerja kanan
    _tulis(p, 407, 103, c.get("objek_pekerjaan", ""), size=8.5)
    _tulis(p, 407, 115, c.get("lama_pekerjaan", ""), size=8.5)
    _tulis(p, 407, 129, c.get("shift", ""), size=8.5)
    _tulis(p, 407, 141, c.get("lokasi_kerja", ""), size=8.5)
    _tulis(p, 407, 154, c.get("instalasi", ""), size=8.5)

    # Tanda vital
    td_raw = str(c.get("td", "")).replace("mmHg", "").replace("mmhg", "").strip()
    if "/" in td_raw:
        td_sis, td_dia = [x.strip() for x in td_raw.split("/", 1)]
    else:
        td_sis = str(_ambil(data, "vital.td1_sis") or c.get("td_sis", "")).strip()
        td_dia = str(_ambil(data, "vital.td1_dia") or c.get("td_dia", "")).strip()

    _tulis(p, 168, 201, td_sis, size=8.5)
    _tulis(p, 192, 201, td_dia, size=8.5)
    _tulis(p, 168, 213, c.get("nadi", ""), size=8.5)
    _tulis(p, 168, 225, c.get("napas", ""), size=8.5)
    _tulis(p, 168, 236, c.get("suhu", ""), size=8.5)
    _tulis(p, 168, 286, c.get("tb_bb_bmi", ""), size=8.5)

    _tulis(p, 325, 200, _ambil(data, "vital.anemis"), size=8)
    _tulis(p, 325, 213, _ambil(data, "vital.icteric"), size=8)
    _tulis(p, 325, 225, _ambil(data, "vital.cyanotic"), size=8)
    _tulis(p, 325, 236, _ambil(data, "mental.gejala_ep"), size=7.5)

    pup_raw = str(_ambil(data, "vital.pupil_diameter", "")).replace("mm", "").strip()
    if "/" in pup_raw:
        pup_kiri, pup_kanan = [x.strip() for x in pup_raw.split("/", 1)]
    else:
        pup_kiri, pup_kanan = pup_raw, ""
    _tulis(p, 215, 261, pup_kiri, size=8)
    _tulis(p, 235, 261, pup_kanan, size=8)

    # Hasil pemeriksaan 1-6
    x_normal, x_kelainan, x_catatan = 332, 378, 405
    baris_ep = [
        ("visus",   340),
        ("kardio",  357),
        ("muskulo", 372),
        ("neuro",   403),
        ("rontgen", 431),
        ("lab",     460),
    ]
    for key, y in baris_ep:
        is_n = c.get(f"ep_{key}_n")
        is_k = c.get(f"ep_{key}_k")
        if key == "visus" and not is_n and not is_k:
            vod = str(_ambil(data, "visus.tk_kanan") or "").strip()
            vos = str(_ambil(data, "visus.tk_kiri") or "").strip()
            buta = str(_ambil(data, "visus.buta_warna") or "").strip().lower()
            if vod or vos or buta:
                if buta in ("", "normal", "tidak buta warna"):
                    is_n = True
                else:
                    is_k = True
        if is_n:
            _gambar_ceklis(p, x_normal, y - 3, ukuran=9)
        if is_k:
            _gambar_ceklis(p, x_kelainan, y - 3, ukuran=9)
        _tulis(p, x_catatan, y, c.get(f"ep_{key}_cat", ""), size=7.5)

    # Coret yang tidak perlu
    romberg = str(_ambil(data, "vital.romberg") or c.get("romberg", "")).strip().lower()
    if romberg in ("negatif", "negative", "-"):
        _coret_teks(p, 167, 194, 247)
    elif romberg in ("positif", "positive", "+"):
        _coret_teks(p, 200, 238, 247)

    pupil = str(_ambil(data, "vital.pupil_ukuran") or c.get("pupil", "")).strip().lower()
    if pupil == "miosis":
        _coret_teks(p, 167, 205, 271)
    elif pupil == "midriasis":
        _coret_teks(p, 212, 240, 271)

    if c.get("ep_r1"):
        _coret_teks(p, 52, 285, 633)
    elif c.get("ep_r2"):
        _coret_teks(p, 71, 255, 615)

    manual = str(_ambil(data, "kesimpulan.pemeriksaan_tambahan") or "").strip()
    teks_tambahan = _ringkas_penunjang_ep(data) if manual in ("", "-", "...", "…") else manual
    _tulis_paragraf(p, 71, 542, 460, 55, teks_tambahan, size=8)
    _tulis(p, 122, 660, c.get("tgl_periksa_ringkas", ""), size=8.5)

    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p, 50, 662, 150, 80, dokter_ttd)
    _tulis(p, 71, 725, dokter_ttd, size=8.5, bold=True)

    if watermark:
        _tambah_watermark(doc)
    hasil = doc.tobytes()
    doc.close()
    return hasil


# =========================================================
# 2. PHM PDF (4 HALAMAN LENGKAP)
# =========================================================
def _buat_phm_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    doc = fitz.open(str(TEMPLATE_PHM))

    # --- HALAMAN 1: IDENTITAS, MENTALIS, VITAL, FISIK ATAS ---
    p1 = doc[0]
    _tulis(p1, 230, 128, c.get("nama", ""), size=8.5)
    _tulis(p1, 230, 142, c.get("lokasi_pemeriksaan", ""), size=8.5)
    _tulis(p1, 230, 155, c.get("no_pendaftaran", ""), size=8.5)
    _tulis(p1, 230, 168, c.get("tgl_periksa_panjang", ""), size=8.5)

    # Status Mentalis 7 poin
    x_m_baik, x_m_tidak = 350, 455
    baris_mental = [
        ("mental.observasi",       225, "baik"),
        ("mental.emosi",           255, "tidak ada"),
        ("mental.isi_fikiran",     288, "tidak ada"),
        ("mental.insight",         323, "normal"),
        ("mental.persepsi",        352, "tidak ada"),
        ("mental.depersonalisasi", 380, "tidak ada"),
        ("mental.orientasi",       415, "baik"),
    ]
    for path, y, nilai_normal in baris_mental:
        val = str(_ambil(data, path, "")).strip().lower()
        if not val:
            continue
        if val == nilai_normal:
            _gambar_ceklis(p1, x_m_baik, y - 2, ukuran=8)
        else:
            _gambar_ceklis(p1, x_m_tidak, y - 2, ukuran=8)

    _tulis(p1, 235, 462, _ambil(data, "mental.psikologis_kelainan"), size=7.5)

    # Tanda Vital
    _tulis(p1, 169, 499, c.get("kesadaran", ""), size=8)
    _tulis(p1, 169, 512, f"{c.get('td_sis', '')}/{c.get('td_dia', '')}" if c.get("td_sis") else "", size=8)
    _tulis(p1, 169, 526, c.get("nadi", ""), size=8)
    _tulis(p1, 310, 532, c.get("napas", ""), size=8)
    _tulis(p1, 310, 505, c.get("suhu", ""), size=8)
    _tulis(p1, 448, 499, c.get("bb", ""), size=8)
    _tulis(p1, 448, 512, c.get("tb", ""), size=8)
    _tulis(p1, 448, 526, c.get("bmi", ""), size=8)
    _tulis(p1, 448, 539, c.get("lingkar_perut", ""), size=8)

    # Centang Fisik Hal. 1 (Normal / Tidak Normal) + Visus
    x_f_n, x_f_k, x_f_ket = 250, 345, 370
    baris_fisik_p1 = [
        ("fisik.kulit",         580),
        ("fisik.kepala",        592),
        ("fisik.telinga_kiri",  670),
        ("fisik.telinga_kanan", 683),
        ("fisik.hidung",        696),
        ("fisik.tonsil",        725),
        ("fisik.pharynx",       738),
        ("fisik.gigi_mulut",    750),
    ]
    for path, y in baris_fisik_p1:
        ok = _status_dari_ket(data, path)
        if ok is True:
            _gambar_ceklis(p1, x_f_n, y - 2, ukuran=8)
        elif ok is False:
            _gambar_ceklis(p1, x_f_k, y - 2, ukuran=8)
            ket = _ambil(data, f"{path}.ket") or _ambil(data, path)
            _tulis(p1, x_f_ket, y, ket, size=7)

    _tulis(p1, x_f_ket, 620, f"VOD: {_ambil(data, 'visus.tk_kanan')}" if _ambil(data, "visus.tk_kanan") else "", size=7.5)
    _tulis(p1, x_f_ket, 631, f"VOS: {_ambil(data, 'visus.tk_kiri')}" if _ambil(data, "visus.tk_kiri") else "", size=7.5)
    _tulis(p1, x_f_ket, 642, _ambil(data, "visus.buta_warna"), size=7.5)

    # --- HALAMAN 2: LAB DARAH, KIMIA, URIN, FESES ---
    p2 = doc[1]
    # Kolom Darah (kiri)
    _tulis(p2, 140, 716, _ambil(data, "lab.darah.hb"), size=7.5)
    _tulis(p2, 140, 729, _ambil(data, "lab.darah.ht"), size=7.5)
    _tulis(p2, 140, 743, _ambil(data, "lab.darah.leukosit"), size=7.5)
    _tulis(p2, 140, 756, _ambil(data, "lab.darah.led"), size=7.5)
    # Kolom Kimia Darah (tengah)
    _tulis(p2, 260, 716, _ambil(data, "lab.kimia.gdp"), size=7.5)
    _tulis(p2, 260, 729, _ambil(data, "lab.kimia.gd2pp"), size=7.5)
    _tulis(p2, 260, 743, _ambil(data, "lab.kimia.hba1c"), size=7.5)
    _tulis(p2, 260, 756, _ambil(data, "lab.kimia.chol"), size=7.5)
    # Kolom Urin (kanan)
    _tulis(p2, 360, 716, _ambil(data, "lab.urin.ph"), size=7.5)
    _tulis(p2, 360, 730, _ambil(data, "lab.urin.protein"), size=7.5)
    _tulis(p2, 360, 743, _ambil(data, "lab.urin.glukosa"), size=7.5)
    _tulis(p2, 360, 756, _ambil(data, "lab.urin.albumin"), size=7.5)
    # Kolom Feses (paling kanan)
    _tulis(p2, 480, 716, _ambil(data, "lab.feses.konsistensi"), size=7)
    _tulis(p2, 480, 730, _ambil(data, "lab.feses.warna"), size=7)

    # --- HALAMAN 3: LAB LANJUTAN, PENUNJANG, SPIROMETRI & AUDIOMETRI ---
    p3 = doc[2]
    # Darah & Hitung Jenis
    _tulis(p3, 140, 83, _ambil(data, "lab.darah.trombosit"), size=7.5)
    _tulis(p3, 140, 109, _ambil(data, "lab.darah.basofil"), size=7.5)
    _tulis(p3, 140, 123, _ambil(data, "lab.darah.eosinofil"), size=7.5)
    _tulis(p3, 140, 137, _ambil(data, "lab.darah.segmen"), size=7.5)
    _tulis(p3, 140, 150, _ambil(data, "lab.darah.limfosit"), size=7.5)
    _tulis(p3, 140, 164, _ambil(data, "lab.darah.monosit"), size=7.5)
    # Kimia lanjutan
    _tulis(p3, 260, 83, _ambil(data, "lab.kimia.hdl"), size=7.5)
    _tulis(p3, 260, 97, _ambil(data, "lab.kimia.ldl"), size=7.5)
    _tulis(p3, 260, 109, _ambil(data, "lab.kimia.ureum"), size=7.5)
    _tulis(p3, 260, 123, _ambil(data, "lab.kimia.kreatinin"), size=7.5)
    _tulis(p3, 260, 137, _ambil(data, "lab.kimia.asam_urat"), size=7.5)
    _tulis(p3, 260, 150, _ambil(data, "lab.kimia.bil_total"), size=7.5)
    _tulis(p3, 260, 164, _ambil(data, "lab.kimia.sgot"), size=7.5)
    _tulis(p3, 260, 178, _ambil(data, "lab.kimia.sgpt"), size=7.5)
    _tulis(p3, 260, 190, _ambil(data, "lab.kimia.alp"), size=7.5)
    _tulis(p3, 260, 204, _ambil(data, "lab.kimia.kolinesterase"), size=7.5)
    _tulis(p3, 260, 216, _ambil(data, "lab.imun.hbsag"), size=7.5)
    # Urin lanjutan & Kehamilan
    _tulis(p3, 360, 83, _ambil(data, "lab.urin.bilirubin"), size=7.5)
    _tulis(p3, 360, 97, _ambil(data, "lab.urin.urobilinogen"), size=7.5)
    _tulis(p3, 360, 123, _ambil(data, "lab.urin.sed_leukosit"), size=7.5)
    _tulis(p3, 360, 137, _ambil(data, "lab.urin.sed_eritrosit"), size=7.5)
    _tulis(p3, 360, 150, _ambil(data, "lab.urin.silinder"), size=7.5)
    _tulis(p3, 360, 164, _ambil(data, "lab.urin.epitel"), size=7.5)
    _tulis(p3, 360, 178, _ambil(data, "lab.urin.kristal"), size=7.5)
    _tulis(p3, 360, 190, _ambil(data, "lab.urin.jamur"), size=7.5)
    _tulis(p3, 360, 204, _ambil(data, "lab.urin.bakteri"), size=7.5)
    _tulis(p3, 360, 216, _ambil(data, "lab.imun.kehamilan"), size=7.5)

    # Penunjang teks (Thorax, USG, EKG, Treadmill)
    _tulis(p3, 180, 233, _ambil(data, "penunjang.thorax"), size=7.5)
    _tulis(p3, 180, 252, _ambil(data, "penunjang.usg"), size=7.5)
    _tulis(p3, 180, 272, _ambil(data, "penunjang.ekg"), size=7.5)
    _tulis(p3, 180, 292, _ambil(data, "penunjang.treadmill"), size=7.5)

    # Audiometri 500–8000 Hz
    x_audio = [345, 368, 395, 425, 450, 478, 505]
    frek = ["500", "1000", "2000", "3000", "4000", "6000", "8000"]
    for i, fr in enumerate(frek):
        _tulis(p3, x_audio[i], 355, _ambil(data, f"penunjang.audiometri.ad.{fr}"), size=7.5)
        _tulis(p3, x_audio[i], 368, _ambil(data, f"penunjang.audiometri.as.{fr}"), size=7.5)
    _tulis(p3, 345, 379, _ambil(data, "penunjang.audiometri.kesimpulan"), size=7)

    # Spirometri (%)
    _tulis(p3, 215, 390, _ambil(data, "penunjang.spiro.vc"), size=7.5)
    _tulis(p3, 215, 410, _ambil(data, "penunjang.spiro.fvc"), size=7.5)
    _tulis(p3, 215, 425, _ambil(data, "penunjang.spiro.fev1"), size=7.5)
    _tulis(p3, 215, 440, _ambil(data, "penunjang.spiro.fev1fvc"), size=7.5)
    _tulis(p3, 120, 455, _ambil(data, "penunjang.spiro_kesimpulan"), size=7.5)

    # Kebugaran, Framingham, SKJ, Penjelasan Kelainan
    _tulis(p3, 160, 485, _ambil(data, "penunjang.kebugaran_metode"), size=7.5)
    _tulis(p3, 260, 485, _ambil(data, "penunjang.kebugaran_hasil"), size=7.5)
    _tulis(p3, 160, 505, _ambil(data, "penunjang.framingham"), size=7.5)
    _tulis(p3, 410, 505, _ambil(data, "penunjang.skor_kv_jakarta"), size=7.5)
    _tulis_paragraf(p3, 70, 575, 460, 90, c.get("penjelasan_kelainan", ""), size=7.5)

    # --- HALAMAN 4: DERAJAT KESEHATAN, KELAIKAN KERJA & DOKTER ---
    p4 = doc[3]
    derajat = str(_ambil(data, "kesimpulan.derajat") or c.get("derajat_kesehatan", "")).strip().upper()
    y_derajat_phm = {
        "P1": 118, "P2": 140, "P3": 160, "P4": 180,
        "P5": 203, "P6": 226, "P7": 245,
    }
    if derajat in y_derajat_phm:
        _gambar_ceklis(p4, 107, y_derajat_phm[derajat], ukuran=9)

    kelaikan = _ambil(data, "kesimpulan.kelaikan", None)
    y_kelaikan_phm = {1: 315, 2: 332, 3: 349, 4: 366, 5: 383}
    try:
        kl_int = int(kelaikan) if kelaikan is not None else None
    except Exception:
        kl_int = None
    if kl_int in y_kelaikan_phm:
        _gambar_ceklis(p4, 107, y_kelaikan_phm[kl_int], ukuran=9)

    _tulis_paragraf(p4, 120, 415, 390, 90, c.get("keterangan_kelaikan", ""), size=8)

    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p4, 400, 580, 150, 60, dokter_ttd)
    _tulis(p4, 400, 650, dokter_ttd, size=8.5, bold=True)

    if watermark:
        _tambah_watermark(doc)
    hasil = doc.tobytes()
    doc.close()
    return hasil


# =========================================================
# 3. PHR PDF (4 HALAMAN: FTW_F002 & F-003)
# =========================================================
def _buat_phr_pdf(c: dict, data: dict, watermark: bool = False) -> bytes:
    doc = fitz.open(str(TEMPLATE_PHR))

    # --- HALAMAN 1: PEMERIKSAAN FISIK, TANDA VITAL & VISUS ---
    p1 = doc[0]
    _tulis(p1, 100, 62, c.get("nama", ""), size=8.5)
    _tulis(p1, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)

    # Tanda Vital (dirapikan agar tidak menabrak label asli)
    _tulis(p1, 60, 148, c.get("tb", ""), size=7.5)
    _tulis(p1, 112, 148, c.get("bb", ""), size=7.5)
    _tulis(p1, 175, 148, c.get("lingkar_perut", ""), size=7.5)
    _tulis(p1, 222, 148, c.get("bmi", ""), size=7.5)
    _tulis(p1, 272, 148, f"{c.get('td_sis', '')}/{c.get('td_dia', '')}" if c.get("td_sis") else "", size=7.5)
    _tulis(p1, 336, 148, c.get("nadi", ""), size=7.5)
    _tulis(p1, 388, 148, c.get("napas", ""), size=7.5)
    _tulis(p1, 438, 148, c.get("suhu", ""), size=7.5)
    _tulis(p1, 495, 148, _ambil(data, "penunjang.skor_kv_jakarta") or c.get("skor_kardio", ""), size=7.5)

    # Visus Lengkap
    _tulis(p1, 78, 222, _ambil(data, "visus.tk_kanan"), size=7.5)
    _tulis(p1, 118, 222, _ambil(data, "visus.tk_kiri"), size=7.5)
    _tulis(p1, 158, 222, _ambil(data, "visus.tk_keduanya"), size=7.5)
    _tulis(p1, 200, 222, _ambil(data, "visus.dk_kanan"), size=7.5)
    _tulis(p1, 240, 222, _ambil(data, "visus.dk_kiri"), size=7.5)
    _tulis(p1, 280, 222, _ambil(data, "visus.dk_keduanya"), size=7.5)
    _tulis(p1, 325, 222, _ambil(data, "visus.depth"), size=7.5)
    _tulis(p1, 375, 218, _ambil(data, "visus.tonometri_od"), size=7.5)
    _tulis(p1, 375, 232, _ambil(data, "visus.tonometri_os"), size=7.5)
    _tulis(p1, 425, 222, _ambil(data, "visus.buta_warna"), size=7.5)
    _tulis(p1, 485, 218, _ambil(data, "visus.lapang_od"), size=7.5)
    _tulis(p1, 485, 232, _ambil(data, "visus.lapang_os"), size=7.5)

    # Centang 21 baris Pemeriksaan Fisik PHR (N / A)
    x_phr_fn, x_phr_fa = 250, 280
    baris_fisik_phr = [
        ("vital.kesadaran",          292),
        ("fisik.kepala",             308),
        ("fisik.mata",               324),
        ("fisik.telinga_kanan",      340),
        ("fisik.gigi_mulut",         356),
        ("fisik.thyroid",            372),
        ("fisik.inspeksi_thorax",    388),
        ("fisik.mammae",             404),
        ("fisik.paru",               420),
        ("fisik.jantung",            436),
        ("fisik.inspeksi_abdomen",   452),
        ("fisik.perkemihan",         468),
        ("fisik.pencernaan",         484),
        ("fisik.colok_dubur",        500),
        ("fisik.ekstremitas_atas",   516),
        ("fisik.tulang_belakang",    532),
        ("fisik.kulit",              548),
        ("fisik.refleks_fisiologis", 564),
        ("fisik.motorik",            580),
        ("fisik.keseimbangan",       596),
    ]
    for path, y in baris_fisik_phr:
        ok = _status_dari_ket(data, path)
        if ok is True:
            _gambar_ceklis(p1, x_phr_fn, y, ukuran=8)
        elif ok is False:
            _gambar_ceklis(p1, x_phr_fa, y, ukuran=8)

    # --- HALAMAN 2: UJI LABORATORIUM & DIAGNOSA KHUSUS ---
    p2 = doc[1]
    _tulis(p2, 100, 62, c.get("nama", ""), size=8.5)
    _tulis(p2, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)

    x_phr_n, x_phr_a, x_phr_td, x_phr_ket = 235, 280, 325, 365
    baris_lab_phr = [
        ("lab.ok",                   "lab.ket",                      140),  # Hematologi Lengkap
        ("lab.ok",                   "lab.ket",                      162),  # Kimia Darah
        ("lab.ok",                   "lab.ket",                      184),  # Analisa urin
        ("penunjang.thorax_ok",      "penunjang.thorax",             206),  # X-Ray Dada
        ("penunjang.ekg_ok",         "penunjang.ekg",                228),  # EKG
        ("penunjang.treadmill_ok",   "penunjang.treadmill",          250),  # Treadmill
        ("penunjang.audiometri.kesimpulan", "penunjang.audiometri.kesimpulan", 272), # Audiogram
        ("penunjang.spiro_kesimpulan", "penunjang.spiro_kesimpulan", 294),  # Spirometri
        ("penunjang.usg_ok",         "penunjang.usg",                316),  # USG Abdomen
    ]
    for path_sts, path_ket, y in baris_lab_phr:
        raw_sts = _ambil(data, path_sts, None)
        lbl = _label_tri(raw_sts)
        if not lbl and isinstance(raw_sts, str) and raw_sts.strip():
            lbl = "Normal" if _status_dari_ket(data, path_sts) is True else "Tidak Normal"
        if lbl == "Normal":
            _gambar_ceklis(p2, x_phr_n, y, ukuran=8)
        elif lbl == "Tidak Normal":
            _gambar_ceklis(p2, x_phr_a, y, ukuran=8)
            _tulis(p2, x_phr_ket, y + 2, _ambil(data, path_ket), size=7)

    baris_diag_phr = [
        ("penunjang.pap_smear_status",   "penunjang.pap_smear_ket",   420),
        ("penunjang.mammography_status", "penunjang.mammography_ket", 442),
        ("penunjang.usg_mammae_status",  "penunjang.usg_mammae_ket",  464),
        ("penunjang.colonoscopy_status", "penunjang.colonoscopy_ket", 508),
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
    _tulis(p3, 100, 62, c.get("nama", ""), size=8.5)
    _tulis(p3, 100, 76, c.get("tgl_lahir_panjang", ""), size=8.5)

    derajat = str(_ambil(data, "kesimpulan.derajat") or c.get("derajat_kesehatan", "")).strip().upper()
    y_derajat = {
        "P1": 152, "P2": 168, "P3": 184, "P4": 200,
        "P5": 216, "P6": 232, "P7": 248,
    }
    if derajat in y_derajat:
        _gambar_ceklis(p3, 55, y_derajat[derajat], ukuran=9)

    kelaikan = _ambil(data, "kesimpulan.kelaikan", None)
    try:
        kl_int = int(kelaikan) if kelaikan is not None else None
    except Exception:
        kl_int = None
    y_kelaikan_phr = {1: 318, 2: 350, 3: 465, 4: 540, 5: 562}
    if kl_int in y_kelaikan_phr:
        _gambar_ceklis(p3, 55, y_kelaikan_phr[kl_int], ukuran=9)

    if str(_ambil(data, "kesimpulan.pakai_kacamata")).lower() == "ya":
        _gambar_ceklis(p3, 55, 588, ukuran=8)
    if str(_ambil(data, "kesimpulan.pakai_alat_dengar")).lower() == "ya":
        _gambar_ceklis(p3, 55, 608, ukuran=8)

    saran = _ambil(data, "kesimpulan.saran", []) or []
    if isinstance(saran, str):
        saran = [s.strip() for s in saran.splitlines() if s.strip()]
    for idx, teks in enumerate(saran[:4]):
        _tulis_paragraf(p3, 85, 386 + idx * 18, 430, 18, teks, size=7)

    _tulis(p3, 70, 710, _ambil(data, "identitas.provider_nama"), size=8)
    dokter_ttd = _ambil(data, "kesimpulan.dokter_ttd") or c.get("dokter", "")
    _tempel_ttd(p3, 200, 647, 150, 60, dokter_ttd)
    _tulis(p3, 215, 710, dokter_ttd, size=8.5, bold=True)
    _tulis(p3, 455, 710, _ambil(data, "kesimpulan.tgl_ttd") or c.get("tgl_periksa_ringkas", ""), size=8.5)

    # --- HALAMAN 4: RESUME EVALUASI KELAIKAN KERJA (F-003) ---
    p4 = doc[3]
    _tulis(p4, 145, 96, c.get("nama", ""), size=8.5)
    _tulis(p4, 145, 110, c.get("tgl_lahir_panjang", ""), size=8)
    jk = {"L": "Laki-laki", "P": "Perempuan"}.get(c.get("jk"), c.get("jk", ""))
    _tulis(p4, 415, 110, jk, size=8)
    _tulis(p4, 145, 126, c.get("perusahaan", ""), size=8)
    _tulis(p4, 415, 126, c.get("lokasi_kerja", ""), size=8)
    _tulis(p4, 145, 140, c.get("jabatan", ""), size=8)
    _tulis(p4, 145, 156, c.get("tgl_periksa_panjang", ""), size=8)
    _tulis(p4, 415, 156, _ambil(data, "identitas.tgl_follow_up"), size=8)

    matriks = _ambil(data, "identitas.matriks")
    if "Lama" in matriks:
        _gambar_ceklis(p4, 345, 96, ukuran=8)
    elif "Baru" in matriks:
        _gambar_ceklis(p4, 435, 96, ukuran=8)

    tipe_kerja = _ambil(data, "identitas.type_pekerjaan")
    if "Office" in tipe_kerja:
        _gambar_ceklis(p4, 345, 140, ukuran=8)
    elif "Field" in tipe_kerja:
        _gambar_ceklis(p4, 435, 140, ukuran=8)

    prosedur = _ambil(data, "identitas.prosedur")
    if prosedur == "Pre-employment":
        _gambar_ceklis(p4, 55, 182, ukuran=8)
    elif prosedur == "Periodic":
        _gambar_ceklis(p4, 215, 182, ukuran=8)
    elif prosedur == "Surveillance":
        _gambar_ceklis(p4, 370, 182, ukuran=8)
    elif prosedur == "Khusus":
        _gambar_ceklis(p4, 55, 198, ukuran=8)
    elif prosedur == "Lainnya":
        _gambar_ceklis(p4, 370, 198, ukuran=8)

    # Derajat Kesehatan B (P1-P7)
    y_derajat_f003 = {
        "P1": 248, "P2": 262, "P3": 276, "P4": 290,
        "P5": 304, "P6": 318, "P7": 336,
    }
    if derajat in y_derajat_f003:
        _gambar_ceklis(p4, 55, y_derajat_f003[derajat], ukuran=8)

    # Status Kelaikan Kerja C (1-5)
    y_kelaikan_f003 = {1: 392, 2: 412, 3: 458, 4: 505, 5: 522}
    if kl_int in y_kelaikan_f003:
        _gambar_ceklis(p4, 55, y_kelaikan_f003[kl_int], ukuran=8)

    _tulis_paragraf(p4, 70, 560, 440, 35, _ambil(data, "kesimpulan.rekomendasi_lain"), size=7.5)

    _tempel_ttd(p4, 60, 587, 150, 60, dokter_ttd)
    _tulis(p4, 70, 650, dokter_ttd, size=8.5, bold=True)
    _tulis(p4, 415, 650, _ambil(data, "kesimpulan.tgl_ttd") or c.get("tgl_periksa_ringkas", ""), size=8.5)
    _tulis(p4, 70, 690, _ambil(data, "identitas.provider_nama"), size=8)
    _tulis(p4, 235, 690, _ambil(data, "identitas.provider_alamat"), size=7.5)
    _tulis(p4, 415, 690, _ambil(data, "identitas.provider_telp"), size=8)

    if watermark:
        _tambah_watermark(doc)
    hasil = doc.tobytes()
    doc.close()
    return hasil


def buat_pdf_bytes(data, kode, watermark: bool = False):
    c = bangun_konteks(data)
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
    return buat_pdf_bytes(data, kode)


def gabung_pdf_bytes(data, daftar_kode, watermark: bool = False):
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
    