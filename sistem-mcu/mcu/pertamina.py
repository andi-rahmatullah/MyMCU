"""Pembaca Excel format "REPORT MCU PERTAMINA" (238 kolom, satu baris = satu pasien).

Sudah disinkronkan dengan seluruh key di halaman/form.py.
"""
import re

from .excel import _KOSONG, _norm, _set, _sisa_setelah_kosong, _teks, konversi

# --------------------------------------------------------------------------------------
# Tabel pemetaan (disinkronkan dengan halaman/form.py)
# --------------------------------------------------------------------------------------
LANGSUNG = [
    # identitas
    ("Nama", "identitas.nama", "teks"),
    ("Tanggal Lahir", "identitas.tgl_lahir", "tgl"),
    ("Jenis Kelamin", "identitas.jk", "jk"),
    ("No RM", "identitas.no_pendaftaran", "teks"),
    ("No Rekam Medis", "identitas.no_pendaftaran", "teks"),
    ("No Reg", "identitas.no_pendaftaran", "teks"),
    ("Direktorat", "identitas.perusahaan", "teks"),
    ("Entitas", "identitas.perusahaan", "teks"),
    ("Jabatan", "identitas.jabatan", "teks"),
    ("UraianSingkatPekerjaan", "identitas.objek_pekerjaan", "teks"),
    ("LokasiKerja", "identitas.lokasi_kerja", "teks"),
    ("TglMCU", "identitas.tgl_periksa", "tgl"),
    ("LokasiMCU", "identitas.lokasi_pemeriksaan", "teks"),
    ("NamaDokter", "identitas.dokter", "teks"),
    # vital (sinkron dengan form.py: td1_sis / td1_dia)
    ("Kesadaran", "vital.kesadaran", "teks"),
    ("TDSistole", "vital.td1_sis", "teks"),
    ("TDDiastole", "vital.td1_dia", "teks"),
    ("Nadi", "vital.nadi", "teks"),
    ("Pernafasan", "vital.napas", "teks"),
    ("Suhu Badan", "vital.suhu", "teks"),
    ("BB", "vital.bb", "teks"),
    ("TB", "vital.tb", "teks"),
    ("LP (Lingkar Pinggang)", "vital.lingkar_perut", "teks"),
    # mental (sinkron dengan form.py)
    ("Status Psikologis (SRQ29)", "mental.psikologis_kelainan", "teks"),
    ("Status Mentalis", "mental.psikologis_kelainan", "teks"),
    # mata / visus (sinkron dengan form.py)
    ("AVOD", "visus.tk_kanan", "teks"),
    ("AVOS", "visus.tk_kiri", "teks"),
    ("Buta Warna", "visus.buta_warna", "teks"),
    ("TestIshihara", "visus.buta_warna", "teks"),
    ("Leher", "fisik.thyroid.ket", "teks"),
    # darah (sinkron dengan form.py)
    ("HB", "lab.darah.hb", "teks"), ("Hematokrit", "lab.darah.ht", "teks"),
    ("Leukosit", "lab.darah.leukosit", "teks"), ("LED", "lab.darah.led", "teks"),
    ("Trombosit", "lab.darah.trombosit", "teks"), ("Basofil", "lab.darah.basofil", "teks"),
    ("Eosinofil", "lab.darah.eosinofil", "teks"), ("Segmen", "lab.darah.segmen", "teks"),
    ("Limfosit", "lab.darah.limfosit", "teks"), ("Monosit", "lab.darah.monosit", "teks"),
    # kimia (sinkron dengan form.py)
    ("GulaDarahPuasa", "lab.kimia.gdp", "teks"), ("GulaDarah2jamPP", "lab.kimia.gd2pp", "teks"),
    ("Hba1c", "lab.kimia.hba1c", "teks"), ("KolesterolTotal", "lab.kimia.chol", "teks"),
    ("HDL", "lab.kimia.hdl", "teks"), ("LDL", "lab.kimia.ldl", "teks"),
    ("Trigliserida", "lab.kimia.tg", "teks"), ("Ureum", "lab.kimia.ureum", "teks"),
    ("Kreatinin", "lab.kimia.kreatinin", "teks"), ("AsamUrat", "lab.kimia.asam_urat", "teks"),
    ("BillTotal", "lab.kimia.bil_total", "teks"), ("SGOT", "lab.kimia.sgot", "teks"),
    ("SGPT", "lab.kimia.sgpt", "teks"), ("ALKFospat", "lab.kimia.alp", "teks"),
    ("Kolinesterase", "lab.kimia.kolinesterase", "teks"), ("HbsAg", "lab.imun.hbsag", "teks"),
    # urin (sinkron dengan form.py)
    ("PH Urine", "lab.urin.ph", "teks"), ("Protein", "lab.urin.protein", "teks"),
    ("ReduksiN", "lab.urin.glukosa", "teks"), ("ReduksiPP", "lab.urin.glukosa", "teks"),
    ("Bilirubin", "lab.urin.bilirubin", "teks"), ("Urobilinogen", "lab.urin.urobilinogen", "teks"),
    ("SelEpithel", "lab.urin.epitel", "teks"), ("LeukositUrine", "lab.urin.sed_leukosit", "teks"),
    ("EritrositUrine", "lab.urin.sed_eritrosit", "teks"), ("Silinder", "lab.urin.silinder", "teks"),
    ("Bakteri", "lab.urin.bakteri", "teks"), ("Jamur", "lab.urin.jamur", "teks"),
    ("Kristal", "lab.urin.kristal", "teks"),
    # penunjang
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
for _fr in ("500", "1000", "2000", "3000", "4000", "6000", "8000"):
    LANGSUNG.append((f"AD {_fr}", f"penunjang.audiometri.ad.{_fr}", "teks"))
    LANGSUNG.append((f"AS {_fr}", f"penunjang.audiometri.as.{_fr}", "teks"))

SARAN_CADANGAN = ["SaranDokter", "Rekomendasi"]

FISIK = [
    ("Kepala", ["kepala"], None), ("Mulut", ["gigi_mulut"], None), ("Tonsil", ["tonsil"], None),
    ("Pharynx", ["pharynx"], None), ("Jantung", ["jantung"], None), ("ParuParu", ["paru"], None),
    ("Hepar", ["hepar"], None), ("Lien", ["lien"], None), ("Kulit", ["kulit"], None),
    ("Haemorhoid", ["haemorhoid"], None), ("Tulang Belakang", ["tulang_belakang"], None),
    ("ReflekFisiologis", ["refleks_fisiologis"], None), ("ReflekPatologis", ["refleks_patologis"], None),
    ("Extremitas", ["ekstremitas_atas", "ekstremitas_bawah"], ["ekstremitas_atas"]),
    ("Telinga", ["telinga_kiri", "telinga_kanan"], None), ("Hidung", ["hidung"], None),
]
PENUNJANG_STATUS = [
    ("EKG", "penunjang.ekg", "penunjang.ekg_ok"),
    ("ToraksFoto", "penunjang.thorax", "penunjang.thorax_ok"),
]
VISUS_STATUS = "Penglihatan"

# Feses: 6 field terstandar sesuai form.py
FESES = [
    ("konsistensi", "Konsistensi", "Konsistensi"),
    ("warna", "Warna", "WarnaFaeces"),
    ("eritrosit", "Eritrosit", "EritrositFaeces"),
    ("leukosit", "Leukosit", "LeukositFaeces"),
    ("amoeba", "Amuba/Protozoa", "AmubaProtozoa"),
    ("telur_cacing", "Telur cacing", "TelorCacing"),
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
    t = _teks(v)
    if t in _KOSONG:
        return None, ""
    n = re.sub(r"\s+", " ", t.lower().strip())
    n = re.sub(r"[\s\.\,;:]+$", "", n)
    if _NORMAL.match(n):
        return True, t
    bagian = [b.strip() for b in re.split(r"[,;]", n) if b.strip()]
    if len(bagian) > 1 and all(":" in b for b in bagian) and \
            all(_NORMAL.match(re.sub(r"[\s\.]+$", "", b.split(":", 1)[1].strip())) for b in bagian):
        return True, t
    if re.search(r"\bnormal\b|tidak ada kelainan|tak ada kelainan", n) and not _NEGASI.search(n) \
            and not _PENYERTA.search(n):
        return True, t
    return False, t


def kelaikan_dari_teks(v):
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
    for n, r in enumerate(baris_awal, start=1):
        normal = {_norm(c) for c in r if c is not None}
        if "nama" in normal and "kesimpulanderajatkesehatan" in normal:
            return n
    return None


def deteksi(ws):
    return _cari_header(list(ws.iter_rows(min_row=1, max_row=10, values_only=True)))


def baca(ws, header_baris, temuan_tidak_normal=False):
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

    judul_dipakai = {_norm(j) for j, _p, _t in LANGSUNG} | {_norm(j) for j, _a, _b in PENUNJANG_STATUS}
    judul_dipakai |= {_norm(j) for j, _a, _b in FISIK} | {_norm(VISUS_STATUS)} | {_norm(x) for x in SARAN_CADANGAN}
    judul_dipakai |= {_norm(j) for _k, _l, j in FESES}
    judul_dipakai |= {_norm("KesimpulanKelaikanKerja"), _norm("Kesimpulan Fit")}
    kolom_cocok = sum(1 for k in idx if k in judul_dipakai)
    tak = [str(h).strip() for h in header
           if h is not None and str(h).strip() and _norm(h) not in judul_dipakai and _norm(h) != "no"]

    rows, diabaikan = [], None
    for n, r in enumerate(semua, start=header_baris + 1):
        if r is None or all(c is None or str(c).strip() == "" for c in r):
            if rows:
                diabaikan = _sisa_setelah_kosong(semua, n)
                break
            continue
        data, cat, temuan = {}, [], []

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
                continue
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

        if "saran" not in data.get("kesimpulan", {}):
            for judul in SARAN_CADANGAN:
                t = _teks(ambil(r, judul))
                if t and t not in _KOSONG:
                    _set(data, "kesimpulan.saran", [t])
                    break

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

        for judul, p_teks, p_ok in PENUNJANG_STATUS:
            ok, t = status_teks(ambil(r, judul))
            if ok is None:
                continue
            _set(data, p_teks, t)
            if ok or temuan_tidak_normal:
                _set(data, p_ok, ok)
            if not ok:
                temuan.append(judul)

        for key_feses, _label, judul in FESES:
            t = _teks(ambil(r, judul))
            if t and t not in _KOSONG:
                _set(data, f"lab.feses.{key_feses}", t)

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
    out = set()
    for k, v in d.items():
        p = f"{pre}{k}"
        if isinstance(v, dict):
            out |= _flat(v, p + ".")
        else:
            out.add(p)
    return out


def pemetaan_md():
    b = ["# Pemetaan kolom Excel 'Report MCU Pertamina' -> form MCU", "",
         "Dibuat otomatis dari `mcu/pertamina.py`. Bila ada beberapa kolom ke satu tujuan, kolom yang",
         "pertama berisi nilai yang dipakai.", "",
         "## Pindah apa adanya", "", "| Kolom Excel | Tujuan di form |", "|---|---|"]
    for j, p, t in LANGSUNG:
        b.append(f"| {j} | `{p}`{' (ditambahkan ke daftar)' if t == '+list' else ''} |")
    b += ["", "## Teks bebas -> status Normal/Tidak normal + keterangan", "",
          "| Kolom Excel | Field form |", "|---|---|"]
    for j, keys, ket in FISIK:
        b.append(f"| {j} | {', '.join('fisik.' + k for k in keys)} |")
    b.append(f"| {VISUS_STATUS} | fisik.visus.ok |")
    for j, pt, po in PENUNJANG_STATUS:
        b.append(f"| {j} | `{pt}` + `{po}` |")
    b += ["", "## Feses (sinkron dengan form.py)", "", "| Field form | Kolom Excel |", "|---|---|"]
    for k, l, j in FESES:
        b.append(f"| lab.feses.{k} ({l}) | {j} |")
    return "\n".join(b) + "\n"
