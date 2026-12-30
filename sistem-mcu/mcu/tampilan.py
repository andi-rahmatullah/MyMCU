"""Tema tampilan (CSS) dan komponen HTML lokal."""
from datetime import date
from html import escape
from pathlib import Path

# =========================================================
# 1. KONFIGURASI TEKS UTAMA
# =========================================================
NAMA_APLIKASI = "My MCU"
SUB_APLIKASI = "TRAK MEDICAL CHECK-UP"

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
         "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
LANGKAH = ["Data Pasien", "Tanda Vital", "Pemeriksaan Fisik", "Laboratorium", "Penunjang", "Kesimpulan"]

# Membaca file CSS dari gaya.css agar kode Python tetap bersih
_PATH_CSS = Path(__file__).parent / "gaya.css"
CSS = f"<style>\n{_PATH_CSS.read_text(encoding='utf-8')}\n</style>"


# =========================================================
# 2. FUNGSI BANTUAN CSS DINAMIS
# =========================================================
def slug(teks):
    return "".join(c.lower() if c.isalnum() else "_" for c in teks)


def css_menu_aktif(judul):
    s = slug(judul)
    return (
        f"<style>"
        f".st-key-nav_{s} a[data-testid='stPageLink-NavLink']{{background:var(--biru-muda)!important;color:var(--biru)!important;font-weight:700}}"
        f".st-key-nav_{s} a p{{font-weight:700!important;color:var(--biru)!important}}"
        f".st-key-nav_{s} [data-testid='stIconMaterial']{{color:var(--biru)!important}}"
        f"</style>"
    )


def css_langkah(aktif: int) -> str:
    """Sembunyikan kartu langkah selain yang aktif."""
    sel = ",".join(f'[class*="st-key-langkah_{n}"]' for n in range(1, len(LANGKAH) + 1) if n != aktif)
    return f"<style>{sel}{{display:none!important}}</style>"


# =========================================================
# 3. KOLEKSI IKON (SVG)
# =========================================================
def _svg(path, w=20, warna="currentColor"):
    return (
        f"<svg width='{w}' height='{w}' viewBox='0 0 24 24' fill='none' stroke='{warna}' "
        f"stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>{path}</svg>"
    )


IKON = {
    "pasien": _svg("<path d='M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2'/><circle cx='12' cy='7' r='4'/>", 22),
    "vital": _svg("<path d='M22 12h-4l-3 9L9 3l-3 9H2'/>", 22),
    "fisik": _svg("<path d='M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6 6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3'/><path d='M8 15v1a6 6 0 0 0 6 6 6 6 0 0 0 6-6v-4'/><circle cx='20' cy='10' r='2'/>", 22),
    "lab": _svg("<path d='M10 2v7.5L4.5 19a2 2 0 0 0 1.7 3h11.6a2 2 0 0 0 1.7-3L14 9.5V2'/><path d='M8.5 2h7M7 16h10'/>", 22),
    "penunjang": _svg("<rect x='2' y='3' width='20' height='14' rx='2'/><path d='M8 21h8M12 17v4M7 10h2l1.5-3 2 6 1.5-3H17'/>", 22),
    "kesimpulan": _svg("<path d='M9 11l3 3L22 4'/><path d='M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11'/>", 22),
    "kalender": _svg("<rect x='3' y='4' width='18' height='18' rx='2'/><path d='M16 2v4M8 2v4M3 10h18'/>", 20, "#2f6fed"),
    "kalender_besar": _svg("<rect x='3' y='4' width='18' height='18' rx='2'/><path d='M16 2v4M8 2v4M3 10h18'/>", 22),
    "logo": _svg("<path d='M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z'/><path d='M7 12h3l1.5-3 2 6 1.5-3H17'/>", 24, "#fff"),
}


# =========================================================
# 4. KOMPONEN HTML (KARTU & HEADER)
# =========================================================
def merek_html():
    return (
        f"<div class='merek'><div class='ikon'>{IKON['logo']}</div>"
        f"<div><b>{escape(NAMA_APLIKASI)}</b><small>{escape(SUB_APLIKASI)}</small></div></div>"
    )


def judul_halaman(eyebrow, judul, sub=""):
    sub_html = f"<p class='sub-halaman'>{escape(sub)}</p>" if sub else ""
    return f"<div class='eyebrow'>{escape(eyebrow)}</div><h1 class='judul-halaman'>{escape(judul)}</h1>{sub_html}"

def css_langkah(aktif: int) -> str:
    """Sembunyikan langkah selain yang aktif beserta pembungkus stLayoutWrapper-nya."""
    sembunyi = []
    for i in range(1, len(LANGKAH) + 1):
        if i != aktif:
            sembunyi.append(f"[data-testid='stLayoutWrapper']:has(> .st-key-langkah_{i})")
            sembunyi.append(f".st-key-langkah_{i}")

    aturan = ", ".join(sembunyi)
    return (
        f"<style>"
        f"{aturan} {{ display: none !important; }}"
        f".st-key-kartu_form [data-testid='stVerticalBlock'] {{ gap: 0.65rem; }}"
        f"</style>"
    )
    
    
def kepala_kartu(kunci, judul, sub, n):
    return (
        f"<div class='kepala-kartu'><div class='kotak'>{IKON[kunci]}</div>"
        f"<div><h2>{escape(judul)}</h2><p>{escape(sub)}</p></div>"
        f"<span class='pil'>Langkah {n} dari {len(LANGKAH)}</span></div>"
    )


def kartu_info_html(data, rec, peringatan):
    i = data.get("identitas", {})
    nama = i.get("nama") or "Pasien baru"
    status = (rec or {}).get("status")
    chip = {"final": ("hijau", "Final"), "draft": ("biru", "Draft")}.get(status, ("abu", "Baru"))
    jk = {"L": "Laki-laki", "P": "Perempuan"}.get(i.get("jk"), "-")

    baris = [
        ("Jenis Kelamin", jk),
        ("Usia", usia(i.get("tgl_lahir"), i.get("tgl_periksa")) or "-"),
        ("Tanggal Lahir", tgl_id(i.get("tgl_lahir"))),
        ("Perusahaan", escape(str(i.get("perusahaan") or "-"))),
        ("Jabatan", escape(str(i.get("jabatan") or "-"))),
    ]
    isi = "".join(f"<div class='baris-info'><span>{a}</span><b>{b}</b></div>" for a, b in baris)

    if peringatan:
        w = (
            f"<div class='peringatan'><div class='ik'>!</div><div><b>Perlu dilengkapi</b>"
            f"<span>{' · '.join(escape(x) for x in peringatan[:3])}</span></div></div>"
        )
    else:
        w = "<div class='peringatan ok'><div class='ik'>✓</div><div><b>Data lengkap</b><span>Siap disimpan dan dibuat dokumennya.</span></div></div>"

    rm = escape(str(i.get("no_pendaftaran") or "belum ada No. RM"))
    return (
        f"<div class='eyebrow-kartu'>Informasi Pasien</div>"
        f"<div class='pasien'><div class='avatar muda'>{escape(inisial(nama))}</div>"
        f"<div><b>{escape(nama)}</b><small>{rm}</small></div>"
        f"<span class='chip {chip[0]}'>{chip[1]}</span></div>{isi}{w}"
    )


def kartu_jadwal_html(data):
    i = data.get("identitas", {})
    return (
        f"<div class='eyebrow-kartu' style='margin-bottom:.7rem'>Pemeriksaan</div>"
        f"<div class='jadwal'><div class='kotak'>{IKON['kalender_besar']}</div>"
        f"<div><small>Tanggal pemeriksaan</small><b>{tgl_id(i.get('tgl_periksa'))}</b>"
        f"<em>{escape(str(i.get('lokasi_pemeriksaan') or 'Lokasi belum diisi'))}</em></div></div>"
    )

def kartu_user_sidebar_html(nama, peran):
    return (
        f"<div class='kartu-user'>"
        f"<div class='avatar'>{escape(inisial(nama))}</div>"
        f"<div><b>{escape(nama)}</b><small>{escape(peran.capitalize())}</small></div>"
        f"</div>"
    )



def tanggal_topbar_html():
    return f"<div class='tgl-atas'>{IKON['kalender']} {tanggal_panjang()}</div>"

def kartu_statistik_html(label, nilai, warna="biru"):
    return f"<div class='kartu-stat {escape(warna)}'><small>{escape(label)}</small><b>{escape(str(nilai))}</b></div>"


def judul_seksi_kartu_html(teks):
    return f"<div class='eyebrow-kartu'>{escape(teks)}</div>"


# =========================================================
# 5. FUNGSI FORMAT TANGGAL & USIA
# =========================================================
def tanggal_panjang(d=None):
    d = d or date.today()
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1][:3]} {d.year}"


def inisial(nama):
    p = [x for x in str(nama or "").split() if x]
    return ("".join(x[0] for x in p[:2]) or "?").upper()


def usia(tgl_lahir, tgl_periksa=None):
    try:
        y, m, d = (int(x) for x in str(tgl_lahir).split("-"))
        lahir = date(y, m, d)
        y, m, d = (int(x) for x in str(tgl_periksa).split("-")) if tgl_periksa else (None,) * 3
        acuan = date(y, m, d) if y else date.today()
    except Exception:
        return ""
    th = acuan.year - lahir.year - ((acuan.month, acuan.day) < (lahir.month, lahir.day))
    return f"{th} tahun" if th >= 0 else ""


def tgl_id(iso):
    try:
        y, m, d = (int(x) for x in str(iso).split("-"))
        return f"{d} {BULAN[m - 1]} {y}"
    except Exception:
        return "-"