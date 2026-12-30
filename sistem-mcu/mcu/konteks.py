"""Mengubah SATU data pasien (dict/JSON) menjadi variabel yang dipakai semua template perusahaan."""
from datetime import date

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
CEK = "✔"

FISIK = [
    "kulit", "kepala", "telinga_kiri", "telinga_kanan", "hidung", "tonsil", "pharynx",
    "gigi_mulut", "thyroid", "kgb_leher", "bentuk_dada", "paru", "jantung", "mammae",
    "kgb_thorax", "hepar", "lien", "hernia", "bising_usus", "ascites", "tumor",
    "haemorhoid", "colok_dubur", "testis", "prostat", "vesica", "genitalia_eks_l",
    "uterus", "ovarium", "vagina", "genitalia_eks_p", "ekstremitas_atas",
    "ekstremitas_bawah", "refleks_fisiologis", "refleks_patologis", "rombeg",
    "lasseque", "tulang_belakang",
]
FREKUENSI = ["500", "1000", "2000", "3000", "4000", "6000", "8000"]
MENTAL = ["obs", "emosi", "pikiran", "insight", "persepsi", "deperson", "orientasi"]


def _tgl(iso):
    try:
        y, m, d = (int(x) for x in str(iso).split("-"))
        return date(y, m, d)
    except Exception:
        return None


def tgl_panjang(iso):
    t = _tgl(iso)
    return f"{HARI[t.weekday()]}, {t.day} {BULAN[t.month - 1]} {t.year}" if t else ""


def tgl_ringkas(iso):
    t = _tgl(iso)
    return f"{t.day} {BULAN[t.month - 1]} {t.year}" if t else ""


def _angka(s):
    try:
        return float(str(s).replace(",", ".").strip())
    except Exception:
        return None


def hitung_bmi(bb, tb):
    b, t = _angka(bb), _angka(tb)
    if not b or not t:
        return ""
    return f"{b / (t / 100) ** 2:.2f}".replace(".", ",")


def _teks(v):
    """Ubah list/tuple atau string menjadi teks rapi tanpa baris kosong berlebihan."""
    if isinstance(v, (list, tuple)):
        return "\n".join(str(x).strip() for x in v if str(x).strip())
    return str(v).strip() if v is not None else ""


def _teks_daftar(v):
    """Format daftar butir dengan awalan '- ' yang rapi tanpa duplikasi strip."""
    if isinstance(v, (list, tuple)):
        baris = [str(x).strip().lstrip("-• ").strip() for x in v if str(x).strip()]
    else:
        baris = [b.strip().lstrip("-• ").strip() for b in str(v or "").splitlines() if b.strip()]
    return "\n".join(f"- {b}" for b in baris)


def _bersih_nilai(v, default="-"):
    """Pastikan nilai kosong tidak tampil sebagai None atau '0' yang membingungkan."""
    s = str(v if v is not None else "").strip()
    return s if s else default


def _status_fisik(item):
    """Ambil status Normal (True) / Tidak Normal (False) dari dict maupun teks."""
    if not isinstance(item, dict):
        teks = str(item or "").strip().lower()
        if not teks:
            return None, ""
        normal_kata = ("normal", "tidak ada", "dalam batas normal", "dbn", "-/-")
        return any(k in teks for k in normal_kata), str(item).strip()

    ok = item.get("ok")
    ket = str(item.get("ket") or "").strip()
    if ok is None and ket:
        low = ket.lower()
        if any(k in low for k in ("normal", "tidak ada", "dalam batas normal", "dbn", "-/-")):
            ok = True
    return ok, ket


def _gabung(oks):
    """Gabungkan beberapa penilaian normal(True)/tidak normal(False): satu saja tidak normal -> tidak normal."""
    oks = [o for o in oks if o is not None]
    if not oks:
        return None
    return all(oks)


def bangun_konteks(d):
    i = d.get("identitas", {})
    v = d.get("vital", {})
    f = d.get("fisik", {})
    lab = d.get("lab", {})
    pj = d.get("penunjang", {})
    ks = d.get("kesimpulan", {})
    ms = d.get("mental", {})

    c = {}

    # 1. Identitas
    c.update({k: val for k, val in i.items()})
    c["tgl_lahir_panjang"] = tgl_panjang(i.get("tgl_lahir"))
    c["tgl_periksa_panjang"] = tgl_panjang(i.get("tgl_periksa"))
    c["tgl_periksa_ringkas"] = tgl_ringkas(i.get("tgl_periksa"))
    c["dokter"] = i.get("dokter", "")

    # 2. Tanda Vital & Antropometri
    c.update(v)
    bmi_val = hitung_bmi(v.get("bb"), v.get("tb"))
    c["bmi"] = bmi_val
    tb_s = _bersih_nilai(v.get("tb"), "")
    bb_s = _bersih_nilai(v.get("bb"), "")
    c["tb_bb_bmi"] = (
        f"{tb_s} cm / {bb_s} kg / {bmi_val}"
        if (tb_s or bb_s or bmi_val)
        else ""
    )
    sis = _bersih_nilai(v.get("td1_sis") or v.get("sis"), "")
    dia = _bersih_nilai(v.get("td1_dia") or v.get("dia"), "")
    c["td"] = f"{sis}/{dia} mmHg" if (sis and dia) else ""
    c["romberg"] = v.get("romberg", "")

    # 3. Pemeriksaan Fisik (sinkron untuk format lama maupun input teks baru)
    for k in FISIK:
        ok, ket = _status_fisik(f.get(k, {}))
        c["n_" + k] = CEK if ok is True else ""
        c["k_" + k] = CEK if ok is False else ""
        c["ket_" + k] = ket

    _, c["ket_paru_jantung_mammae"] = _status_fisik(f.get("paru", {}))
    _, c["ket_ekstremitas"] = _status_fisik(f.get("ekstremitas_atas", {}))

    visus = f.get("visus", {}) if isinstance(f.get("visus"), dict) else {}
    od, os_ = visus.get("od", ""), visus.get("os", "")
    c["ket_visus"] = f"VOD : {od}\nVOS : {os_}" if (od or os_) else ""
    _, c["ket_buta_warna"] = _status_fisik(f.get("buta_warna", {}))
    _, c["ket_leher"] = _status_fisik(f.get("leher", {}))

    cd_ok, cd_ket = _status_fisik(f.get("colok_dubur", {}))
    c["ket_colok_dubur"] = (
        ("Kelainan : " + cd_ket) if (cd_ok is False and cd_ket) else cd_ket
    )

    # 4. Status Mental
    for k in MENTAL:
        ok = ms.get(k)
        c[f"ms_{k}_n"] = CEK if ok is True else ""
        c[f"ms_{k}_k"] = CEK if ok is False else ""
    c["psikologis"] = ms.get("psikologis", "Normal")

    # 5. Laboratorium (termasuk Imunologi & Narkoba)
    c.update({"lab_" + k: _bersih_nilai(x, "") for k, x in lab.get("darah", {}).items()})
    c.update({"lab_" + k: _bersih_nilai(x, "") for k, x in lab.get("kimia", {}).items()})
    c.update({"urin_" + k: _bersih_nilai(x, "") for k, x in lab.get("urin", {}).items()})
    c.update({"feses_" + k: _bersih_nilai(x, "") for k, x in lab.get("feses", {}).items()})
    c.update({"imun_" + k: _bersih_nilai(x, "") for k, x in lab.get("imun", {}).items()})
    c.update({"narkoba_" + k: _bersih_nilai(x, "") for k, x in lab.get("narkoba", {}).items()})

    # 6. Penunjang
    for k in (
        "thorax", "usg", "ekg", "treadmill", "spiro_kesimpulan",
        "kebugaran_metode", "kebugaran_metode_lain", "kebugaran_hasil",
        "framingham", "skor_kv_jakarta",
    ):
        c[k] = _bersih_nilai(pj.get(k), "")

    au = pj.get("audiometri", {})
    for fr in FREKUENSI:
        c["audio_ad_" + fr] = _bersih_nilai(au.get("ad", {}).get(fr), "")
        c["audio_as_" + fr] = _bersih_nilai(au.get("as", {}).get(fr), "")
    c["audio_kesimpulan"] = _bersih_nilai(au.get("kesimpulan"), "")

    for k in ("vc", "fvc", "fev1", "fev1fvc"):
        val = pj.get("spiro", {}).get(k)
        c["spiro_" + k] = "-" if str(val or "").strip() in ("", "0") else str(val).strip()

    # 7. Kesimpulan (terpisah rapi & tidak duplikat strip)
    c["pemeriksaan_khusus"] = _teks_daftar(ks.get("pemeriksaan_khusus"))
    c["penunjang_lain"] = _teks_daftar(ks.get("penunjang_lain"))
    c["penjelasan_kelainan"] = _teks_daftar(ks.get("penjelasan_kelainan"))
    c["keterangan_kelaikan"] = _teks_daftar(ks.get("saran", []))

    for n in range(1, 8):
        c[f"p{n}"] = CEK if ks.get("derajat") == f"P{n}" else ""
    for n in range(1, 6):
        c[f"kl{n}"] = CEK if ks.get("kelaikan") == n else ""

    # 8. Turunan untuk format EP (Fit to Work Pertamina EP)
    muskulo_status = [
        _status_fisik(f.get(k, {}))[0]
        for k in ("ekstremitas_atas", "ekstremitas_bawah", "tulang_belakang")
    ]
    muskulo_ket = [
        _status_fisik(f.get(k, {}))[1]
        for k in ("ekstremitas_atas", "ekstremitas_bawah", "tulang_belakang")
        if _status_fisik(f.get(k, {}))[0] is False
    ]

    neuro_status = [
        _status_fisik(f.get(k, {}))[0]
        for k in ("refleks_fisiologis", "refleks_patologis", "rombeg", "lasseque")
    ]
    neuro_ket = [
        _status_fisik(f.get(k, {}))[1]
        for k in ("refleks_fisiologis", "refleks_patologis", "rombeg", "lasseque")
        if _status_fisik(f.get(k, {}))[0] is False
    ]

    ep = {
        "visus": (visus.get("ok"), c["ket_visus"].replace("\n", ", ")),
        "kardio": (pj.get("ekg_ok"), pj.get("ekg", "")),
        "muskulo": (_gabung(muskulo_status), "; ".join(x for x in muskulo_ket if x)),
        "neuro": (_gabung(neuro_status), "; ".join(x for x in neuro_ket if x)),
        "rontgen": (pj.get("thorax_ok"), pj.get("thorax", "")),
        "lab": (lab.get("ok"), lab.get("ket", "")),
    }
    for k, (ok, cat) in ep.items():
        c[f"ep_{k}_n"] = CEK if ok is True else ""
        c[f"ep_{k}_k"] = CEK if ok is False else ""
        c[f"ep_{k}_cat"] = cat if (ok is False or k == "visus") else ""

    risiko = ks.get("ep_risiko")
    c["ep_r1"] = (CEK + " ") if risiko == "signifikan" else ""
    c["ep_r2"] = (CEK + " ") if risiko == "tidak" else ""
    c["pemeriksaan_tambahan"] = _teks(ks.get("pemeriksaan_tambahan")) or "." * 60

# =========================================================
    # ALIAS OTOMATIS UNTUK PLACEHOLDER PHM.docx & EP.docx
    # =========================================================
    # Tekanan Darah
    c["td_sis"] = c.get("td_sis") or v.get("td1_sis") or ""
    c["td_dia"] = c.get("td_dia") or v.get("td1_dia") or ""

    # Alias Lab Darah
    darah = lab.get("darah", {})
    c["lab_hb"]     = c.get("lab_hb") or darah.get("hb", "")
    c["lab_ht"]     = c.get("lab_ht") or darah.get("ht", "")
    c["lab_leu"]    = c.get("lab_leu") or darah.get("leukosit", "")
    c["lab_led"]    = c.get("lab_led") or darah.get("led", "")
    c["lab_trombo"] = c.get("lab_trombo") or darah.get("trombosit", "")
    c["lab_baso"]   = c.get("lab_baso") or darah.get("basofil", "")
    c["lab_eos"]    = c.get("lab_eos") or darah.get("eosinofil", "")
    c["lab_neu"]    = c.get("lab_neu") or darah.get("segmen", "") or darah.get("neutrofil", "")
    c["lab_lim"]    = c.get("lab_lim") or darah.get("limfosit", "")
    c["lab_mono"]   = c.get("lab_mono") or darah.get("monosit", "")

    # Alias Lab Kimia
    kimia = lab.get("kimia", {})
    c["lab_kol"]    = c.get("lab_kol") or kimia.get("chol", "") or kimia.get("kolesterol", "")
    c["lab_hbsag"]  = c.get("lab_hbsag") or lab.get("imun", {}).get("hbsag", "")

    # Alias Lab Urin
    urin = lab.get("urin", {})
    c["urin_reduksi"] = c.get("urin_reduksi") or urin.get("glukosa", "")
    c["urin_albumin"] = c.get("urin_albumin") or urin.get("mikroalbumin", "")
    c["urin_lu"]      = c.get("urin_lu") or urin.get("sed_leukosit", "")
    c["urin_eu"]      = c.get("urin_eu") or urin.get("sed_eritrosit", "")
    c["urin_sldr"]    = c.get("urin_sldr") or urin.get("silinder", "")
    c["urin_kehamilan"] = c.get("urin_kehamilan") or urin.get("kehamilan", "")

    # Alias Lab Feses (Makroskopis: 57, 58 | Mikroskopis: 61, 63, 64, 65)
    feses = lab.get("feses", {})
    c["feses_57"] = c.get("feses_57") or feses.get("konsistensi", "")
    c["feses_58"] = c.get("feses_58") or feses.get("warna", "")
    c["feses_61"] = c.get("feses_61") or feses.get("lendir", "")
    c["feses_63"] = c.get("feses_63") or feses.get("eritrosit", "")
    c["feses_64"] = c.get("feses_64") or feses.get("leukosit", "")
    c["feses_65"] = c.get("feses_65") or feses.get("amoeba", "") or feses.get("telur_cacing", "")

    return c