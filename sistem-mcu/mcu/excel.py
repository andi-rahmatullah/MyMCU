"""Excel <-> data pasien. Satu baris = satu pasien; baris 1 = nama kolom.

    buat_template(contoh)  -> bytes .xlsx (sheet Data kosong, Contoh, Petunjuk)
    baca_excel(file)       -> (daftar baris, info)   tiap baris = dict data pasien (format sama dgn JSON)

Nama kolom boleh memakai judul di template ("Fisik: Hidung (status)") ATAU jalur data
("fisik.hidung.ok"); huruf besar/kecil dan tanda baca diabaikan.
"""
import io
import re
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import skema as S
from .konteks import FISIK, FREKUENSI, MENTAL

# --------------------------------------------------------------------------------------
# Daftar kolom: (jalur, judul, tipe, grup)
# --------------------------------------------------------------------------------------
def kolom():
    k = []
    add = lambda path, judul, tipe, grup: k.append((path, judul, tipe, grup))
    for key, lbl, tipe in S.IDENTITAS:
        add(f"identitas.{key}", lbl, tipe, "Identitas")
    for key, lbl in S.VITAL:
        add(f"vital.{key}", lbl, "teks", "Vital")
    for key in MENTAL:
        add(f"mental.{key}", f"Mental: {S.NAMA_MENTAL.get(key, key)}", "tri", "Mental")
    add("mental.psikologis", "Mental: Kesimpulan psikologis", "teks", "Mental")
    for key in FISIK:
        lbl = S.LABEL_FISIK.get(key, key.replace("_", " ").capitalize())
        add(f"fisik.{key}.ok", f"Fisik: {lbl} (status)", "tri", "Fisik")
        add(f"fisik.{key}.ket", f"Fisik: {lbl} (keterangan)", "teks", "Fisik")
    add("fisik.visus.ok", "Fisik: Visus (status)", "tri", "Fisik")
    add("fisik.visus.od", "Fisik: Visus VOD", "teks", "Fisik")
    add("fisik.visus.os", "Fisik: Visus VOS", "teks", "Fisik")
    add("fisik.buta_warna.ket", "Fisik: Buta warna", "teks", "Fisik")
    add("fisik.leher.ket", "Fisik: Leher", "teks", "Fisik")
    add("lab.ok", "Lab: Status keseluruhan", "tri", "Lab")
    add("lab.ket", "Lab: Keterangan", "teks", "Lab")
    for key, lbl in S.LAB_DARAH.items():
        add(f"lab.darah.{key}", f"Darah: {lbl}", "teks", "Lab")
    for key, lbl in S.LAB_KIMIA.items():
        add(f"lab.kimia.{key}", f"Kimia: {lbl}", "teks", "Lab")
    for key, lbl in S.LAB_URIN.items():
        add(f"lab.urin.{key}", f"Urin: {lbl}", "teks", "Lab")
    for n, lbl in zip(S.FESES_BARIS, S.FESES_LABEL):
        add(f"lab.feses.{n}", f"Feses {lbl}", "teks", "Lab")
    for key, lbl, tipe in S.PENUNJANG:
        add(f"penunjang.{key}", lbl, tipe, "Penunjang")
    for fr in FREKUENSI:
        add(f"penunjang.audiometri.ad.{fr}", f"Audiometri AD {fr}", "teks", "Penunjang")
        add(f"penunjang.audiometri.as.{fr}", f"Audiometri AS {fr}", "teks", "Penunjang")
    for key, lbl in S.SPIRO.items():
        add(f"penunjang.spiro.{key}", f"Spirometri {lbl}", "teks", "Penunjang")
    add("kesimpulan.derajat", "Derajat kesehatan (P1-P7)", "derajat", "Kesimpulan")
    add("kesimpulan.kelaikan", "Kelaikan kerja (1-5)", "kelaikan", "Kesimpulan")
    add("kesimpulan.ep_risiko", "Risiko EP (tidak/signifikan)", "risiko", "Kesimpulan")
    add("kesimpulan.penjelasan_kelainan", "Penjelasan kelainan", "list", "Kesimpulan")
    add("kesimpulan.saran", "Saran / keterangan kelaikan", "list", "Kesimpulan")
    add("kesimpulan.pemeriksaan_khusus", "Pemeriksaan khusus", "list", "Kesimpulan")
    add("kesimpulan.penunjang_lain", "Penunjang lain", "list", "Kesimpulan")
    add("kesimpulan.pemeriksaan_tambahan", "Pemeriksaan tambahan (EP)", "teks", "Kesimpulan")
    juduls = [c[1] for c in k]
    assert len(set(juduls)) == len(juduls), "judul kolom ganda"
    return k


def _norm(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


# --------------------------------------------------------------------------------------
# Konversi nilai sel -> nilai data
# --------------------------------------------------------------------------------------
_YA = {"normal", "n", "ya", "y", "true", "1", "ok", "✔", "v", "benar", "wnl"}
_TIDAK = {"tidaknormal", "abnormal", "k", "kelainan", "tidak", "false", "0", "x", "tdknormal", "tidakok"}
_KOSONG = {"", "-", "—", "–"}


def _teks(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Ya" if v else "Tidak"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else str(v).replace(".", ",")
    if isinstance(v, (datetime, date)):
        return v.strftime("%d/%m/%Y")
    return str(v).strip()


def _tgl(v):
    if isinstance(v, datetime):
        return v.date().isoformat(), None
    if isinstance(v, date):
        return v.isoformat(), None
    s = _teks(v)
    if not s:
        return None, None
    if s.isdigit() and len(s) == 8:          # tarikan sistem: 19830513 (yyyymmdd); cadangan: ddmmyyyy
        for f in ("%Y%m%d", "%d%m%Y"):
            try:
                return datetime.strptime(s, f).date().isoformat(), None
            except ValueError:
                pass
    for f in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, f).date().isoformat(), None
        except ValueError:
            pass
    return None, f"tanggal '{s}' tidak terbaca (pakai dd/mm/yyyy atau yyyymmdd)"


def konversi(tipe, v):
    """Kembalikan (nilai, catatan). nilai None = kosong -> tidak diisi (form pakai nilai awal)."""
    if v is None or (isinstance(v, str) and v.strip() in _KOSONG):
        return None, None
    if tipe == "teks":
        t = _teks(v)
        return (t or None), None
    if tipe == "list":
        t = _teks(v)
        items = [x.strip() for x in re.split(r"[\n;]+", t) if x.strip()]
        return (items or None), None
    if tipe == "tgl":
        return _tgl(v)
    if tipe == "tri":
        if isinstance(v, bool):
            return v, None
        n = _norm(_teks(v))
        if n in _YA:
            return True, None
        if n in _TIDAK:
            return False, None
        return None, f"status '{_teks(v)}' tidak dikenali (pakai Normal / Tidak normal)"
    if tipe == "jk":
        n = _norm(_teks(v))
        if n in ("l", "lakilaki", "pria", "male", "m"):
            return "L", None
        if n in ("p", "perempuan", "wanita", "female", "f"):
            return "P", None
        return None, f"jenis kelamin '{_teks(v)}' tidak dikenali (L/P)"
    if tipe == "derajat":
        m = re.search(r"P\s*([1-7])", _teks(v).upper())
        if m:
            return f"P{m.group(1)}", None
        return None, f"derajat '{_teks(v)}' tidak dikenali (P1-P7)"
    if tipe == "kelaikan":
        m = re.match(r"\s*([1-5])\b", _teks(v))
        if m:
            return int(m.group(1)), None
        return None, f"kelaikan '{_teks(v)}' tidak dikenali (1-5)"
    if tipe == "risiko":
        n = _norm(_teks(v))
        if "tidak" in n:
            return "tidak", None
        if "signifikan" in n:
            return "signifikan", None
        return None, f"risiko EP '{_teks(v)}' tidak dikenali (tidak/signifikan)"
    return None, None


def _set(d, path, val):
    *dirs, leaf = path.split(".")
    for p in dirs:
        d = d.setdefault(p, {})
    d[leaf] = val


def _get(d, path):
    for p in path.split("."):
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d


# --------------------------------------------------------------------------------------
# Baca Excel
# --------------------------------------------------------------------------------------
def _sisa_setelah_kosong(it, baris_kosong):
    """Hitung baris berisi data setelah baris kosong pertama (tidak diimpor). Mengembalikan (baris_awal, jumlah) atau None."""
    awal, jml = None, 0
    for n, r in enumerate(it, start=baris_kosong + 1):
        if r is not None and any(c is not None and str(c).strip() != "" for c in r):
            awal = awal or n
            jml += 1
    return (awal, jml) if jml else None


def baca_excel(sumber, temuan_tidak_normal=False):
    """sumber: path atau file-like (.xlsx). Mengembalikan (rows, info).
    rows: [{"baris": nomor_baris_excel, "data": dict, "catatan": [str, ...]}]
    info: {"sheet", "kolom_cocok", "tak_dikenali": [judul, ...]}"""
    wb = load_workbook(sumber, data_only=True, read_only=True)
    ws = wb["Data"] if "Data" in wb.sheetnames else wb[wb.sheetnames[0]]
    from . import pertamina          # import di sini agar tidak melingkar
    h = pertamina.deteksi(ws)
    if h:                            # format "Report MCU Pertamina"
        hasil = pertamina.baca(ws, h, temuan_tidak_normal)
        wb.close()
        return hasil
    cols = kolom()
    peta = {}
    for path, judul, tipe, _g in cols:
        peta[_norm(judul)] = (path, tipe)
        peta[_norm(path)] = (path, tipe)

    it = ws.iter_rows(values_only=True)
    try:
        header = next(it)
    except StopIteration:
        raise ValueError("Sheet kosong.")
    idx, tak = {}, []
    for j, h in enumerate(header):
        if h is None or str(h).strip() == "":
            continue
        m = peta.get(_norm(h))
        if m:
            idx.setdefault(m[0], (j, m[1]))
        else:
            tak.append(str(h).strip())
    if not idx:
        raise ValueError("Tidak ada nama kolom yang cocok. Gunakan template dari tombol Unduh template.")

    rows, diabaikan = [], None
    for n, r in enumerate(it, start=2):
        if r is None or all(c is None or str(c).strip() == "" for c in r):
            if rows:
                diabaikan = _sisa_setelah_kosong(it, n)
                break
            continue
        data, cat = {}, []
        for path, (j, tipe) in idx.items():
            v = r[j] if j < len(r) else None
            nilai, c = konversi(tipe, v)
            if c:
                cat.append(c)
            if nilai is not None:
                _set(data, path, nilai)
        if not _get(data, "identitas.nama"):
            cat.append("nama kosong")
        rows.append({"baris": n, "data": data, "catatan": cat})
    wb.close()
    return rows, {"sheet": ws.title, "kolom_cocok": len(idx), "tak_dikenali": tak, "diabaikan": diabaikan}


# --------------------------------------------------------------------------------------
# Template
# --------------------------------------------------------------------------------------
_WARNA = {"Identitas": "DCE6F1", "Vital": "E2EFDA", "Mental": "FFF2CC", "Fisik": "FCE4D6",
          "Lab": "EDEDED", "Penunjang": "D9E1F2", "Kesimpulan": "F8CBAD"}


def _nilai_sel(tipe, v):
    if v is None:
        return None
    if tipe == "tri":
        return {True: "Normal", False: "Tidak normal"}.get(v)
    if tipe == "list":
        return "\n".join(map(str, v)) if isinstance(v, list) else str(v)
    if tipe == "tgl":
        try:
            y, m, d = (int(x) for x in str(v).split("-"))
            return date(y, m, d)
        except Exception:
            return None
    if tipe == "kelaikan":
        return int(v)
    return v if v != "" else None


def _isi_sheet(ws, cols, data=None):
    for j, (path, judul, tipe, grup) in enumerate(cols, start=1):
        c = ws.cell(row=1, column=j, value=judul)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor=_WARNA[grup])
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = 28 if tipe in ("list",) or "keterangan" in judul else 16
        if data is not None:
            v = _nilai_sel(tipe, _get(data, path))
            if v is not None:
                cell = ws.cell(row=2, column=j, value=v)
                if tipe == "tgl":
                    cell.number_format = "DD/MM/YYYY"
                if tipe == "list":
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[1].height = 45
    ws.freeze_panes = "B2"


def buat_template(contoh=None):
    """Excel template: sheet Data (kosong + pilihan dropdown), Contoh (1 pasien fiktif), Petunjuk."""
    cols = kolom()
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    _isi_sheet(ws, cols)
    for j, (path, judul, tipe, grup) in enumerate(cols, start=1):
        if tipe == "tgl":
            for r in range(2, 501):
                ws.cell(row=r, column=j).number_format = "DD/MM/YYYY"

    pilihan = {"tri": "Normal,Tidak normal", "jk": "L,P", "derajat": "P1,P2,P3,P4,P5,P6,P7",
               "kelaikan": "1,2,3,4,5", "risiko": "tidak,signifikan"}
    for tipe, daftar in pilihan.items():
        dv = DataValidation(type="list", formula1=f'"{daftar}"', allow_blank=True, showErrorMessage=False)
        ws.add_data_validation(dv)
        for j, (_p, _j, t, _g) in enumerate(cols, start=1):
            if t == tipe:
                dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}500")

    if contoh is not None:
        wc = wb.create_sheet("Contoh")
        _isi_sheet(wc, cols, contoh)

    wp = wb.create_sheet("Petunjuk")
    baris = [
        "PETUNJUK PENGISIAN",
        "1. Isi sheet 'Data': satu baris = satu pasien. Baris 1 (judul kolom) jangan diubah/dihapus.",
        "2. Boleh mengosongkan kolom yang tidak dipakai, atau menghapus kolom yang tidak perlu.",
        "3. Kolom status (Normal / Tidak normal): pilih dari dropdown. Kosong = belum dinilai (tidak dicentang).",
        "4. Tanggal: dd/mm/yyyy. Jenis kelamin: L atau P. Derajat: P1-P7. Kelaikan: 1-5. Risiko EP: tidak / signifikan.",
        "5. Kolom daftar (Penjelasan kelainan, Saran, dst.): satu butir per baris di dalam sel (Alt+Enter) atau pisahkan dengan titik koma (;).",
        "6. Penilaian klinis (status, derajat, kelaikan, risiko) tetap diisi dokter/petugas; aplikasi tidak menyimpulkannya.",
        "7. Lihat sheet 'Contoh' untuk satu pasien fiktif yang sudah terisi.",
        "8. Data pasien asli: jangan diunggah ke tempat yang belum aman (lihat catatan keamanan di README).",
    ]
    for i, t in enumerate(baris, start=1):
        c = wp.cell(row=i, column=1, value=t)
        if i == 1:
            c.font = Font(bold=True, size=13)
    wp.column_dimensions["A"].width = 130

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
