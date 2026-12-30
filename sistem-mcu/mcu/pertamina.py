"""Pembaca Excel format "REPORT MCU PERTAMINA" (238 kolom, satu baris = satu pasien).

Dikenali otomatis oleh mcu.excel.baca_excel lewat judul kolom (Nama, KesimpulanDerajatKesehatan, ...).
Seluruh pemetaan kolom ada di tabel di bawah; ringkasannya: docs/pemetaan_pertamina.md.

Prinsip:
- Angka/teks dipindahkan apa adanya (angka Excel 14.8 -> "14,8").
- Kolom pemeriksaan fisik/penunjang berisi teks bebas. Teks yang jelas "Normal" -> status Normal.
  Teks lain yang tidak kosong -> teks jadi keterangan dan dicatat di "catatan"; statusnya dibiarkan kosong
  (default, dokter menilai) atau dibaca Tidak normal (temuan_tidak_normal=True).
- Penilaian klinis lain (status mental per butir, risiko EP, status lab keseluruhan) TIDAK diisi.
"""
import re

from .excel import _KOSONG, _norm, _set, _sisa_setelah_kosong, _teks, konversi

# --------------------------------------------------------------------------------------
# Tabel pemetaan
# --------------------------------------------------------------------------------------
# (judul kolom Pertamina, jalur data, tipe)  -- bila beberapa kolom menuju jalur yang sama,
# yang pertama berisi nilai yang dipakai.
LANGSUNG = [
    # identitas
    ("Nama", "identitas.nama", "teks"),
    ("Tanggal Lahir", "identitas.tgl_lahir", "tgl"),
    ("Jenis Kelamin", "identitas.jk", "jk"),
    ("No RM", "identitas.no_pendaftaran", "teks"),            # sama seperti Mail Merge lama (PHM: No RM)
    ("No Rekam Medis", "identitas.no_pendaftaran", "teks"),
    ("No Reg", "identitas.no_pendaftaran", "teks"),
    ("Direktorat", "identitas.perusahaan", "teks"),     # field "Perusahaan" di template EP = kolom Direktorat
    ("Entitas", "identitas.perusahaan", "teks"),
    ("Jabatan", "identitas.jabatan", "teks"),
    ("UraianSingkatPekerjaan", "identitas.objek_pekerjaan", "teks"),
    ("LokasiKerja", "identitas.lokasi_kerja", "teks"),
    ("TglMCU", "identitas.tgl_periksa", "tgl"),
    ("LokasiMCU", "identitas.lokasi_pemeriksaan", "teks"),
    ("NamaDokter", "identitas.dokter", "teks"),
    # vital
    ("Kesadaran", "vital.kesadaran", "teks"),
    ("TDSistole", "vital.td_sis", "teks"),
    ("TDDiastole", "vital.td_dia", "teks"),
    ("Nadi", "vital.nadi", "teks"),
    ("Pernafasan", "vital.napas", "teks"),
    ("Suhu Badan", "vital.suhu", "teks"),
    ("BB", "vital.bb", "teks"),
    ("TB", "vital.tb", "teks"),
    ("LP (Lingkar Pinggang)", "vital.lingkar_perut", "teks"),
    # mental (hanya kesimpulan psikologis; 7 butir status mental dinilai dokter)
    ("Status Psikologis (SRQ29)", "mental.psikologis", "teks"),
    ("Status Mentalis", "mental.psikologis", "teks"),
    # mata
    ("AVOD", "fisik.visus.od", "teks"),
    ("AVOS", "fisik.visus.os", "teks"),
    ("Buta Warna", "fisik.buta_warna.ket", "teks"),
    ("TestIshihara", "fisik.buta_warna.ket", "teks"),
    ("Leher", "fisik.leher.ket", "teks"),
    # darah
    ("HB", "lab.darah.hb", "teks"), ("Hematokrit", "lab.darah.ht", "teks"),
    ("Leukosit", "lab.darah.leu", "teks"), ("LED", "lab.darah.led", "teks"),
    ("Trombosit", "lab.darah.trombo", "teks"), ("Basofil", "lab.darah.baso", "teks"),
    ("Eosinofil", "lab.darah.eos", "teks"), ("Segmen", "lab.darah.neu", "teks"),
    ("Limfosit", "lab.darah.lim", "teks"), ("Monosit", "lab.darah.mono", "teks"),
    # kimia
    ("GulaDarahPuasa", "lab.kimia.gdp", "teks"), ("GulaDarah2jamPP", "lab.kimia.gd2pp", "teks"),
    ("Hba1c", "lab.kimia.hba1c", "teks"), ("KolesterolTotal", "lab.kimia.kol", "teks"),
    ("HDL", "lab.kimia.hdl", "teks"), ("LDL", "lab.kimia.ldl", "teks"),
    ("Trigliserida", "lab.kimia.tg", "teks"), ("Ureum", "lab.kimia.ureum", "teks"),
    ("Kreatinin", "lab.kimia.kreatinin", "teks"), ("AsamUrat", "lab.kimia.asam_urat", "teks"),
    ("BillTotal", "lab.kimia.bil_total", "teks"), ("SGOT", "lab.kimia.sgot", "teks"),
    ("SGPT", "lab.kimia.sgpt", "teks"), ("ALKFospat", "lab.kimia.alp", "teks"),
    ("Kolinesterase", "lab.kimia.kolinesterase", "teks"), ("HbsAg", "lab.kimia.hbsag", "teks"),
    # urin
    ("PH Urine", "lab.urin.ph", "teks"), ("Protein", "lab.urin.protein", "teks"),
    ("ReduksiN", "lab.urin.reduksi", "teks"), ("ReduksiPP", "lab.urin.reduksi", "teks"),
    ("Bilirubin", "lab.urin.bilirubin", "teks"), ("Urobilinogen", "lab.urin.urobilinogen", "teks"),
    ("SelEpithel", "lab.urin.epitel", "teks"), ("LeukositUrine", "lab.urin.lu", "teks"),
    ("EritrositUrine", "lab.urin.eu", "teks"), ("Silinder", "lab.urin.sldr", "teks"),
    ("Bakteri", "lab.urin.bakteri", "teks"), ("Jamur", "lab.urin.jamur", "teks"),
    ("Kristal", "lab.urin.kristal", "teks"),
    # penunjang (teks hasil; status Normal/Tidak normal diturunkan di bawah)
    ("TreadmillTest", "penunjang.treadmill", "teks"),
    ("USG Abdomen", "penunjang.usg", "teks"),
    ("Spirometri", "penunjang.spiro_kesimpulan", "teks"),
    ("Audiometri", "penunjang.audiometri.kesimpulan", "teks"),
    ("StatusKebugaran", "penunjang.kebugaran_hasil", "teks"),
    ("Status Kebugaran Napfa", "penunjang.kebugaran_hasil", "teks"),
    ("Framingham", "penunjang.framingham", "teks"),
    ("Risiko Cardiovascular (SKJ)", "penunjang.skor_kv_jakarta", "teks"),
    # kesimpulan
    ("KesimpulanDerajatKesehatan", "kesimpulan.derajat", "derajat"),
    ("Kesimpulan1", "kesimpulan.penjelasan_kelainan", "+list"),
    ("Kesimpulan2", "kesimpulan.penjelasan_kelainan", "+list"),
    ("Kesimpulan3", "kesimpulan.penjelasan_kelainan", "+list"),
    ("Saran1", "kesimpulan.saran", "+list"),
    ("Saran2", "kesimpulan.saran", "+list"),
    ("Saran3", "kesimpulan.saran", "+list"),
]
# audiometri: AD/AS per frekuensi (250 Hz tidak ada di form)
for _fr in ("500", "1000", "2000", "3000", "4000", "6000", "8000"):
    LANGSUNG.append((f"AD {_fr}", f"penunjang.audiometri.ad.{_fr}", "teks"))
    LANGSUNG.append((f"AS {_fr}", f"penunjang.audiometri.as.{_fr}", "teks"))

# Cadangan untuk "saran" bila Saran1-3 semuanya kosong
SARAN_CADANGAN = ["SaranDokter", "Rekomendasi"]

# Kolom pemeriksaan fisik: judul -> (kunci fisik yang diberi status, kunci yang diberi keterangan)
FISIK = [
    ("Kepala", ["kepala"], None), ("Mulut", ["gigi_mulut"], None), ("Tonsil", ["tonsil"], None),
    ("Pharynx", ["pharynx"], None), ("Jantung", ["jantung"], None), ("ParuParu", ["paru"], None),
    ("Hepar", ["hepar"], None), ("Lien", ["lien"], None), ("Kulit", ["kulit"], None),
    ("Haemorhoid", ["haemorhoid"], None), ("Tulang Belakang", ["tulang_belakang"], None),
    ("ReflekFisiologis", ["refleks_fisiologis"], None), ("ReflekPatologis", ["refleks_patologis"], None),
    ("Extremitas", ["ekstremitas_atas", "ekstremitas_bawah"], ["ekstremitas_atas"]),
    ("Telinga", ["telinga_kiri", "telinga_kanan"], None), ("Hidung", ["hidung"], None),
]
# Kolom penunjang bertipe teks + status: judul -> (jalur teks, jalur status)
PENUNJANG_STATUS = [
    ("EKG", "penunjang.ekg", "penunjang.ekg_ok"),
    ("ToraksFoto", "penunjang.thorax", "penunjang.thorax_ok"),
]
VISUS_STATUS = "Penglihatan"   # -> fisik.visus.ok

# Feses: 6 sel template PHM (2 baris Makroskopis, 4 baris Mikroskopis). Nilai ditulis berlabel.
FESES = [
    (57, "Konsistensi", "Konsistensi"), (58, "Warna", "WarnaFaeces"),
    (61, "Eritrosit", "EritrositFaeces"), (63, "Leukosit", "LeukositFaeces"),
    (64, "Amuba/Protozoa", "AmubaProtozoa"), (65, "Telur cacing", "TelorCacing"),
]

# --------------------------------------------------------------------------------------
# Deteksi & konversi
# --------------------------------------------------------------------------------------
_NORMAL = re.compile(
    r"^(?:dalam batas normal|batas normal|normal(?: sinus rhythm)?|nsr|dbn|wnl|"
    r"tidak ada kelainan|tak ada kelainan|tidak tampak kelainan|tidak ditemukan kelainan)$")


_NEGASI = re.compile(r"tidak normal|tak normal|tdk normal|abnormal|kurang normal|tidak dalam batas normal")
_PENYERTA = re.compile(r"[,;+]|\bdengan\b|\bnamun\b|\bkecuali\b|\btetapi\b|\bdisertai\b|\bhanya\b|\bminimal\b")


def status_teks(v):
    """Teks bebas -> (ok, teks). ok: True (jelas normal) / False (ada isi lain) / None (kosong).
    'Jelas normal' = persis frasa normal baku, ATAU kalimat pendek berisi 'normal'/'tidak ada kelainan'
    tanpa negasi dan tanpa penyerta (koma, 'dengan', 'namun', ...). Selebihnya False."""
    t = _teks(v)
    if t in _KOSONG:
        return None, ""
    n = re.sub(r"\s+", " ", t.lower().strip())
    n = re.sub(r"[\s\.\,;:]+$", "", n)
    if _NORMAL.match(n):
        return True, t
    # bentuk "Atas : Normal, Bawah : Normal": setiap bagian berlabel dan SEMUA nilainya frasa normal baku
    bagian = [b.strip() for b in re.split(r"[,;]", n) if b.strip()]
    if len(bagian) > 1 and all(":" in b for b in bagian) and \
            all(_NORMAL.match(re.sub(r"[\s\.]+$", "", b.split(":", 1)[1].strip())) for b in bagian):
        return True, t
    if re.search(r"\bnormal\b|tidak ada kelainan|tak ada kelainan", n) and not _NEGASI.search(n) \
            and not _PENYERTA.search(n):
        return True, t
    return False, t


def kelaikan_dari_teks(v):
    """Teks kategori kelaikan -> 1-5 (sesuai daftar di template PHM) atau None."""
    t = _teks(v).lower()
    m = re.match(r"\s*([1-5])\b", t)
    if m:
        return int(m.group(1))
    if re.search(r"unfit|tidak\s+(?:laik|fit|layak)", t):
        return 4 if "sementara" in t else 5
    if re.search(r"pembatasan|penyesuaian|restriksi|restriction", t):
        return 3
    if re.search(r"catatan|note", t):
        return 2
    if re.search(r"\bfit\b|laik|layak", t):
        return 1
    return None


def _cari_header(baris_awal):
    """Cari baris judul (maks 10 baris pertama). Mengembalikan nomor baris (1-based) atau None."""
    for n, r in enumerate(baris_awal, start=1):
        normal = {_norm(c) for c in r if c is not None}
        if "nama" in normal and "kesimpulanderajatkesehatan" in normal:
            return n
    return None


def deteksi(ws):
    return _cari_header(list(ws.iter_rows(min_row=1, max_row=10, values_only=True)))


def baca(ws, header_baris, temuan_tidak_normal=False):
    """Baca semua pasien. Mengembalikan (rows, info) seperti mcu.excel.baca_excel.
    temuan_tidak_normal=False: teks selain 'Normal' masuk ke keterangan, status dibiarkan kosong (dokter menilai).
    temuan_tidak_normal=True : teks selain 'Normal' dibaca sebagai status Tidak normal."""
    semua = ws.iter_rows(min_row=header_baris, values_only=True)
    header = next(semua)
    idx = {}
    for j, h in enumerate(header):
        if h is not None and str(h).strip():
            idx.setdefault(_norm(h), j)

    dipakai = set()

    def ambil(r, judul):
        j = idx.get(_norm(judul))
        if j is None:
            return None
        dipakai.add(_norm(judul))
        return r[j] if j < len(r) else None

    # judul yang dipakai (untuk laporan kolom tidak dipakai)
    judul_dipakai = {_norm(j) for j, _p, _t in LANGSUNG} | {_norm(j) for j, _a, _b in PENUNJANG_STATUS}
    judul_dipakai |= {_norm(j) for j, _a, _b in FISIK} | {_norm(VISUS_STATUS)} | {_norm(x) for x in SARAN_CADANGAN}
    judul_dipakai |= {_norm(j) for _n, _l, j in FESES}
    judul_dipakai |= {_norm("KesimpulanKelaikanKerja"), _norm("Kesimpulan Fit")}
    kolom_cocok = sum(1 for k in idx if k in judul_dipakai)
    tak = [str(h).strip() for h in header
           if h is not None and str(h).strip() and _norm(h) not in judul_dipakai and _norm(h) != "no"]

    rows, diabaikan = [], None
    for n, r in enumerate(semua, start=header_baris + 1):
        if r is None or all(c is None or str(c).strip() == "" for c in r):
            if rows:        # data pasien berakhir di baris kosong pertama (di bawahnya biasanya blok isian manual)
                diabaikan = _sisa_setelah_kosong(semua, n)
                break
            continue
        data, cat, temuan = {}, [], []

        # --- kolom langsung
        for judul, path, tipe in LANGSUNG:
            v = ambil(r, judul)
            if tipe == "+list":
                t = _teks(v)
                if t and t not in _KOSONG:
                    cur = data
                    *dirs, leaf = path.split(".")
                    for p in dirs:
                        cur = cur.setdefault(p, {})
                    cur.setdefault(leaf, []).append(t)
                continue
            if tipe == "teks" and path in _flat(data):
                continue  # sudah terisi dari kolom prioritas lebih tinggi
            if tipe in ("tgl", "jk", "derajat") and path in _flat(data):
                continue
            if tipe == "derajat":
                t = _teks(v)
                m = re.search(r"P?\s*([1-7])\b", t.upper()) if t not in _KOSONG else None
                if m:
                    _set(data, path, f"P{m.group(1)}")
                elif t not in _KOSONG:
                    cat.append(f"derajat '{t}' tidak terbaca (P1-P7)")
                continue
            nilai, c = konversi(tipe, v)
            if c:
                cat.append(f"{judul}: {c}")
            if nilai is not None:
                _set(data, path, nilai)

        # --- saran cadangan
        if "saran" not in data.get("kesimpulan", {}):
            for judul in SARAN_CADANGAN:
                t = _teks(ambil(r, judul))
                if t and t not in _KOSONG:
                    _set(data, "kesimpulan.saran", [t])
                    break

        # --- kelaikan kerja
        for judul in ("KesimpulanKelaikanKerja", "Kesimpulan Fit"):
            t = _teks(ambil(r, judul))
            if t and t not in _KOSONG:
                k = kelaikan_dari_teks(t)
                if k:
                    _set(data, "kesimpulan.kelaikan", k)
                else:
                    cat.append(f"{judul} '{t}' tidak terbaca sebagai kategori kelaikan (isi manual)")
                break
        dipakai.update({_norm("KesimpulanKelaikanKerja"), _norm("Kesimpulan Fit")})

        # --- pemeriksaan fisik (teks bebas -> status + keterangan)
        for judul, keys, ket_ke in FISIK:
            ok, t = status_teks(ambil(r, judul))
            if ok is None:
                continue
            if ok or temuan_tidak_normal:
                for k in keys:
                    _set(data, f"fisik.{k}.ok", ok)
            if not ok:
                for k in (ket_ke or keys):
                    _set(data, f"fisik.{k}.ket", t)
                temuan.append(judul)
        ok, _t = status_teks(ambil(r, VISUS_STATUS))
        if ok is not None:
            if ok or temuan_tidak_normal:
                _set(data, "fisik.visus.ok", ok)
            if not ok:
                temuan.append("Penglihatan")

        # --- penunjang bertatus
        for judul, p_teks, p_ok in PENUNJANG_STATUS:
            ok, t = status_teks(ambil(r, judul))
            if ok is None:
                continue
            _set(data, p_teks, t)
            if ok or temuan_tidak_normal:
                _set(data, p_ok, ok)
            if not ok:
                temuan.append(judul)

        # --- feses (sel berlabel)
        for nomor, label, judul in FESES:
            t = _teks(ambil(r, judul))
            if t and t not in _KOSONG:
                _set(data, f"lab.feses.{nomor}", f"{label} : {t}")

        if temuan:
            if temuan_tidak_normal:
                cat.append("Info: teks selain 'Normal' dibaca sebagai Tidak normal pada " + ", ".join(temuan)
                           + " - mohon dicek dokter.")
            else:
                cat.append("Info: berisi teks selain 'Normal' pada " + ", ".join(temuan)
                           + " - teks masuk ke keterangan, status Normal/Tidak normal dibiarkan kosong untuk dinilai dokter.")
        if not data.get("identitas", {}).get("nama"):
            cat.append("nama kosong")
        rows.append({"baris": n, "data": data, "catatan": cat})

    return rows, {"sheet": ws.title, "format": "Report MCU Pertamina", "kolom_cocok": kolom_cocok,
                  "tak_dikenali": tak, "diabaikan": diabaikan}


def _flat(d, pre=""):
    """Himpunan jalur yang sudah terisi (untuk aturan 'kolom prioritas pertama menang')."""
    out = set()
    for k, v in d.items():
        p = f"{pre}{k}"
        if isinstance(v, dict):
            out |= _flat(v, p + ".")
        else:
            out.add(p)
    return out


def pemetaan_md():
    """Tabel pemetaan (Markdown) langsung dari konstanta di atas."""
    b = ["# Pemetaan kolom Excel 'Report MCU Pertamina' -> form MCU", "",
         "Dibuat otomatis dari `mcu/pertamina.py`. Bila ada beberapa kolom ke satu tujuan, kolom yang",
         "pertama berisi nilai yang dipakai.", "",
         "## Pindah apa adanya", "", "| Kolom Excel | Tujuan di form |", "|---|---|"]
    for j, p, t in LANGSUNG:
        b.append(f"| {j} | `{p}`{' (ditambahkan ke daftar)' if t == '+list' else ''} |")
    b += ["", "## Teks bebas -> status Normal/Tidak normal + keterangan", "",
          "Teks yang jelas normal (`Normal`, `Dalam batas normal`, `Tidak ada kelainan`, `NSR`, atau kalimat pendek berisi 'normal' "
          "tanpa negasi/penyerta) menjadi Normal. Teks lain yang tidak kosong masuk ke keterangan dan dicatat sebagai info per pasien; "
          "statusnya dibiarkan kosong (dokter menilai) atau dibaca Tidak normal, sesuai pilihan saat unggah.",
          "", "| Kolom Excel | Field form |", "|---|---|"]
    for j, keys, ket in FISIK:
        b.append(f"| {j} | {', '.join('fisik.' + k for k in keys)} |")
    b.append(f"| {VISUS_STATUS} | fisik.visus.ok |")
    for j, pt, po in PENUNJANG_STATUS:
        b.append(f"| {j} | `{pt}` + `{po}` |")
    b += ["", "## Kategori kelaikan", "",
          "`KesimpulanKelaikanKerja` (cadangan: `Kesimpulan Fit`) -> kelaikan 1-5: berisi angka 1-5 dipakai langsung; "
          "'unfit/tidak laik' + 'sementara' = 4; 'unfit/tidak laik' = 5; 'pembatasan/penyesuaian' = 3; "
          "'catatan' = 2; 'fit/laik' = 1. Tidak terbaca -> dikosongkan dan diberi catatan.", "",
          "## Feses (6 sel PHM, ditulis berlabel)", "", "| Sel PHM | Kolom Excel |", "|---|---|"]
    for n, l, j in FESES:
        b.append(f"| feses_{n} ({l}) | {j} |")
    b += ["", "## Tidak diisi (sengaja)", "",
          "- Status mental per butir (7 butir), risiko EP, status laboratorium keseluruhan, Romberg/Lasseque, "
          "anemis/ikterik/sianosis, pupil: tidak ada padanan di Excel, tetap diisi dokter di form.",
          "- Kolom Excel lain yang tidak punya tempat di dokumen EP/PHM diabaikan (daftar ditampilkan saat unggah)."]
    return "\n".join(b) + "\n"
