"""Sekali jalan: mengubah template Word asli (EP, PHM) menjadi template ber-penanda {{ ... }}.
Pemakaian:  python buat_template.py asli/EP.docx asli/PHM_BARU.docx
Template asli tidak diubah; hasilnya ditulis ke folder templates/."""
import copy, sys
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

def _rpr_acuan(p):
    """Format acuan: run bersuara teks TERAKHIR di paragraf (nilai), bila tidak ada pakai format tanda paragraf."""
    cari = None
    for r in p._p.iter(qn("w:r")):
        if r.find(qn("w:rPr")) is not None and any((t.text or "").strip() for t in r.iter(qn("w:t"), qn("w:instrText"))):
            cari = r.find(qn("w:rPr"))
    if cari is None:
        cari = p._p.find(qn("w:pPr") + "/" + qn("w:rPr"))
    return copy.deepcopy(cari) if cari is not None else None

def _bersihkan_run(p, teks, rpr=None):
    """Kosongkan paragraf (termasuk field Word lama) lalu isi satu run baru berisi teks."""
    rpr = rpr if rpr is not None else _rpr_acuan(p)
    for ch in list(p._p):
        if ch.tag != qn("w:pPr"):
            p._p.remove(ch)
    r = p.add_run(teks)
    if rpr is not None:
        for old in r._r.findall(qn("w:rPr")):
            r._r.remove(old)
        r._r.insert(0, rpr)

def isi(cell, teks, tengah=False, simbol=False):
    """Ganti isi sel dengan teks penanda, format run pertama dipertahankan."""
    ps = cell.paragraphs
    for extra in ps[1:]:
        extra._p.getparent().remove(extra._p)
    p = ps[0]
    _bersihkan_run(p, teks)
    if tengah:
        p.alignment = 1
    if simbol:
        rpr = p.runs[0]._r.get_or_add_rPr()
        f = rpr.find(qn("w:rFonts"))
        if f is None:
            f = OxmlElement("w:rFonts"); rpr.insert(0, f)
        for a in ("ascii", "hAnsi", "eastAsia", "cs"):
            f.set(qn("w:" + a), "Segoe UI Symbol")

def ambil_model(cell):
    p = cell.paragraphs[0]
    rpr = None
    for r in p._p.iter(qn("w:r")):
        if any("\u2714" in (t.text or "") for t in r.iter(qn("w:t"), qn("w:instrText"))):
            rpr = r.find(qn("w:rPr"))
    if rpr is None:
        rpr = _rpr_acuan(p)
    ppr = p._p.find(qn("w:pPr"))
    return (copy.deepcopy(ppr) if ppr is not None else None, copy.deepcopy(rpr) if rpr is not None else None)

def isi_centang(cell, nama, model):
    """Sel centang: paragraf baru dengan perataan dan font simbol sama seperti centang asli."""
    ppr, rpr = model
    tc = cell._tc
    for p in tc.findall(qn("w:p")):
        tc.remove(p)
    baru = OxmlElement("w:p")
    if ppr is not None:
        baru.append(copy.deepcopy(ppr))
    tc.append(baru)
    _bersihkan_run(Paragraph(baru, cell), "{{ %s }}" % nama, copy.deepcopy(rpr) if rpr is not None else None)

def hapus_paragraf(p):
    p._p.getparent().remove(p._p)

# ---------------------------------------------------------------- PHM
FISIK = {5:"kulit",6:"kepala",11:"telinga_kiri",12:"telinga_kanan",13:"hidung",15:"tonsil",16:"pharynx",
 17:"gigi_mulut",19:"thyroid",20:"kgb_leher",22:"bentuk_dada",23:"paru",24:"jantung",25:"mammae",
 26:"kgb_thorax",28:"hepar",29:"lien",30:"hernia",31:"bising_usus",32:"ascites",33:"tumor",
 34:"haemorhoid",35:"colok_dubur",37:"testis",38:"prostat",39:"vesica",40:"genitalia_eks_l",
 42:"uterus",43:"ovarium",44:"vagina",45:"genitalia_eks_p",46:"ekstremitas_atas",47:"ekstremitas_bawah",
 48:"refleks_fisiologis",49:"refleks_patologis",50:"rombeg",51:"lasseque",52:"tulang_belakang"}
# baris yang hanya punya keterangan (tanpa centang), dan baris yang kolom keterangannya digabung
KET_SAJA = {8:"visus", 9:"buta_warna", 18:"leher"}
KET_GABUNG = {23:"paru_jantung_mammae", 46:"ekstremitas"}   # baris 24,25 / 47 ikut sel yang sama
FREKUENSI = ["500","1000","2000","3000","4000","6000","8000"]
MENTAL = ["obs","emosi","pikiran","insight","persepsi","deperson","orientasi"]

def buat_phm(src, dst):
    d = Document(src)
    t0, tm, tf, t3, t4, t5 = d.tables
    for r, v in enumerate(["nama","lokasi_pemeriksaan","no_pendaftaran","tgl_periksa_panjang"]):
        isi(t0.rows[r].cells[1], ": {{ %s }}" % v)
    model = ambil_model(tm.rows[0].cells[3])
    for r, k in enumerate(MENTAL):
        isi_centang(tm.rows[r].cells[5], "ms_%s_k" % k, model)
        isi_centang(tm.rows[r].cells[3], "ms_%s_n" % k, model)
    for p in d.paragraphs:
        if p.text.startswith("Bila tidak normal"):
            _bersihkan_run(p, "Bila tidak normal, tulis kelainannya : {{ psikologis }}")

    R = tf.rows
    isi(R[0].cells[2], ": {{ kesadaran }}")
    isi(R[0].cells[10], ": {{ suhu }}")
    isi(R[0].cells[16], ": {{ bb }}")
    isi(R[1].cells[2], ": {{ td_sis }}/{{ td_dia }}mmHg")
    isi(R[1].cells[16], ": {{ tb }}")
    isi(R[2].cells[2], ": {{ nadi }}")
    isi(R[2].cells[10], ": {{ napas }}")
    isi(R[2].cells[16], ": {{ bmi }}")
    isi(R[3].cells[16], ": {{ lingkar_perut }}")
    model = ambil_model(R[5].cells[6])          # sel ✔ asli
    for r, k in FISIK.items():
        if k != "colok_dubur":
            isi_centang(R[r].cells[9], "k_" + k, model)
        isi_centang(R[r].cells[6], "n_" + k, model)
    for r, k in FISIK.items():
        if k in ("jantung","mammae","ekstremitas_bawah"):
            continue                              # ikut sel keterangan gabungan
        nama = {"paru":"paru_jantung_mammae","ekstremitas_atas":"ekstremitas"}.get(k, k)
        isi(R[r].cells[12], "{{ ket_%s }}" % nama)
    for r, k in KET_SAJA.items():
        isi(R[r].cells[12], "{{ ket_%s }}" % k)

    # laboratorium
    lab0 = {56:"Hemoglobin : {{ lab_hb }}",57:"Hematokrit : {{ lab_ht }}",58:"Leukosit : {{ lab_leu }}",
            59:"LED : {{ lab_led }}",60:"Trombosit : {{ lab_trombo }}",62:"Basofil ( {{ lab_baso }} )",
            63:"Eosinofil ( {{ lab_eos }} )",64:"Neutrofil ( {{ lab_neu }} )",65:"Limfosit ( {{ lab_lim }} )",
            66:"Monosit ( {{ lab_mono }} )"}
    lab4 = {56:"Gula Darah Puasa : {{ lab_gdp }}",57:"Gula Darah 2 PP : {{ lab_gd2pp }}",58:"HbA1C : {{ lab_hba1c }}",
            59:"Kolesterol Total : {{ lab_kol }}",60:"HDL Kolesterol : {{ lab_hdl }}",61:"LDL Kolesterol : {{ lab_ldl }}",
            62:"Ureum : {{ lab_ureum }}",63:"Kreatinin : {{ lab_kreatinin }}",64:"Asam Urat : {{ lab_asam_urat }}",
            65:"Bilirubin Total : {{ lab_bil_total }}",66:"SGOT : {{ lab_sgot }}",67:"SGPT : {{ lab_sgpt }}",
            68:"Alkali Fosfatase : {{ lab_alp }}",69:"Kolinesterase : {{ lab_kolinesterase }}",70:"HbsAg : {{ lab_hbsag }}"}
    lab9 = {56:"Ph : {{ urin_ph }}",57:"Protein : {{ urin_protein }}",58:"Reduksi : {{ urin_reduksi }}",
            59:"Albumin : {{ urin_albumin }}",60:"Bilirubin : {{ urin_bilirubin }}",61:"Urobilinogen : {{ urin_urobilinogen }}",
            62:"Sedimen : LU ( {{ urin_lu }} )",63:"EU ( {{ urin_eu }} )",64:"Sldr ( {{ urin_sldr }} )",
            65:"Epitel ( {{ urin_epitel }} )",66:"Kristal ( {{ urin_kristal }} )",67:"Jamur ( {{ urin_jamur }} )",
            68:"Bakteri ( {{ urin_bakteri }} )",69:"Tes Kehamilan : {{ urin_kehamilan }}"}
    lab13 = {57:"{{ feses_57 }}",58:"{{ feses_58 }}",61:"{{ feses_61 }}",63:"{{ feses_63 }}",
             64:"{{ feses_64 }}",65:"{{ feses_65 }}"}
    for col, m in ((0,lab0),(4,lab4),(9,lab9),(13,lab13)):
        for r, s in m.items():
            isi(R[r].cells[col], s)

    isi(R[71].cells[4], "{{ thorax }}"); isi(R[72].cells[4], "{{ usg }}")
    isi(R[73].cells[4], "{{ ekg }}");    isi(R[74].cells[4], "{{ treadmill }}")
    for r, v in zip(range(76,80), ["vc","fvc","fev1","fev1fvc"]):
        isi(R[r].cells[5], ": {{ spiro_%s }}" % v)
    audio = R[76].cells[9].tables[0]            # tabel audiogram di dalam sel
    for j, f in enumerate(FREKUENSI):
        isi(audio.rows[1].cells[j + 1], "{{ audio_ad_%s }}" % f, tengah=True)
        isi(audio.rows[2].cells[j + 1], "{{ audio_as_%s }}" % f, tengah=True)
    isi(audio.rows[3].cells[1], "{{ audio_kesimpulan }}", tengah=True)
    isi(R[80].cells[0], "Kesimpulan : {{ spiro_kesimpulan }}")
    isi(R[82].cells[1], ": {{ kebugaran_metode }}"); isi(R[82].cells[14], ": {{ kebugaran_metode_lain }}")
    isi(R[83].cells[1], ": {{ kebugaran_hasil }}")
    isi(R[84].cells[3], ": {{ framingham }}"); isi(R[84].cells[15], ": {{ skor_kv_jakarta }}")
    isi(R[86].cells[0], "{{ pemeriksaan_khusus }}")
    isi(R[88].cells[0], "{{ penunjang_lain }}")
    isi(R[90].cells[0], "{{ penjelasan_kelainan }}")

    m3 = ambil_model(t3.rows[3].cells[0]); m4 = ambil_model(t4.rows[1].cells[0])
    for r in range(7):
        isi_centang(t3.rows[r].cells[0], "p%d" % (r + 1), m3)
    for r in range(5):                           # 5 pilihan kelaikan kerja
        isi_centang(t4.rows[r].cells[0], "kl%d" % (r + 1), m4)
    isi(t5.rows[1].cells[2], "{{ dokter }}")

    ps = d.paragraphs
    awal = next(i for i, p in enumerate(ps) if p.text.strip().startswith("-Olahraga"))
    _bersihkan_run(ps[awal], "{{ keterangan_kelaikan }}")
    for p in ps[awal + 1:]:
        if p.text.strip().startswith("-"):
            hapus_paragraf(p)
    d.save(dst)

# ---------------------------------------------------------------- EP
EP_ROWS = ["visus","kardio","muskulo","neuro","rontgen","lab"]

def buat_ep(src, dst):
    d = Document(src)
    t0, t1, t2 = d.tables
    for r, v in enumerate(["nama","tgl_lahir_panjang","jk","perusahaan","jabatan"]):
        isi(t0.rows[r].cells[2], ": {{ %s }}" % v)
    for r, v in enumerate(["objek_pekerjaan","lama_pekerjaan","shift","lokasi_kerja","instalasi"]):
        isi(t0.rows[r].cells[5], ": {{ %s }}" % v)
    R = t1.rows
    isi(R[1].cells[1], ": {{ td_sis }} / {{ td_dia }} mmHg")
    isi(R[2].cells[1], ": {{ nadi }} x/mnt")
    isi(R[3].cells[1], ": {{ napas }} x/mnt")
    isi(R[4].cells[1], ":  {{ suhu }} celcius")
    isi(R[5].cells[1], ": {{ romberg }}")
    isi(R[6].cells[1], ": Diameter : {{ pupil_diameter }}")
    isi(R[7].cells[1], ": {{ pupil_reaksi }}")
    isi(R[8].cells[1], ": {{ tb }} / {{ bb }} / {{ bmi }}")
    for r, v in ((1,"anemis"),(2,"ikterik"),(3,"sianosis")):
        isi(R[r].cells[3], ": {{ %s }}" % v)
    for i, k in enumerate(EP_ROWS):
        row = t2.rows[i + 1]
        isi(row.cells[1], "{{ ep_%s_n }}" % k, tengah=True, simbol=True)
        isi(row.cells[2], "{{ ep_%s_k }}" % k, tengah=True, simbol=True)
        isi(row.cells[3], "{{ ep_%s_cat }}" % k)
    for p in d.paragraphs:
        t = p.text.strip()
        if t.startswith("......") and len(t) > 100:
            _bersihkan_run(p, "{{ pemeriksaan_tambahan }}")
        elif t.startswith("1 Memiliki"):
            _bersihkan_run(p, "{{ ep_r1 }}1 Memiliki Risiko kesehatan yang signifikan")
        elif t.startswith("2 Tidak Memiliki"):
            _bersihkan_run(p, "{{ ep_r2 }}2 Tidak Memiliki Risiko Kesehatan Yang Signifikan")
        elif t.startswith("Balikpapan,"):
            _bersihkan_run(p, "Balikpapan, {{ tgl_periksa_ringkas }}")
        elif t.startswith(".....") and len(t) < 60:
            _bersihkan_run(p, "{{ dokter }}")
    d.save(dst)

if __name__ == "__main__":
    ep, phm = sys.argv[1], sys.argv[2]
    buat_ep(ep, "templates/EP.docx")
    buat_phm(phm, "templates/PHM.docx")
    print("Selesai: templates/EP.docx dan templates/PHM.docx")
