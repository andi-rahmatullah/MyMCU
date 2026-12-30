"""Lapisan layanan: SEMUA akses data lewat sini. Memeriksa izin per peran dan mencatat log audit.
Catatan audit hanya berisi id, TIDAK PERNAH nama pasien atau isi pemeriksaan."""
import csv
import io
import time
from datetime import date, datetime, timedelta

from sqlalchemy import func, or_, select

from . import db, keamanan
from .db import Audit, Pemeriksaan, Pengaturan, User

PERAN = ("admin", "dokter", "petugas")
IZIN = {
    "admin":   {"buat", "ubah", "lihat", "cetak", "final", "buka_final", "hapus", "masa_simpan",
                "kelola_user", "audit", "purge", "ekspor_json"},
    "dokter":  {"buat", "ubah", "lihat", "cetak", "final", "buka_final", "masa_simpan"},
    "petugas": {"buat", "ubah", "lihat", "cetak"},
}
BATAS_GAGAL = 5
KUNCI_MENIT = 15


class Gagal(Exception):
    """Kesalahan yang aman ditampilkan ke pengguna."""


def boleh(aktor, izin) -> bool:
    return bool(aktor) and izin in IZIN.get(aktor.get("peran"), set())


def _wajib(aktor, izin):
    if not boleh(aktor, izin):
        raise Gagal("Anda tidak punya izin untuk tindakan ini.")


def catat(aktor, aksi, objek="", objek_id="", ket=""):
    """aktor: dict pengguna, atau string username (untuk login gagal)."""
    uname, peran = (aktor, "") if isinstance(aktor, str) else (aktor["username"], aktor["peran"])
    with db.sesi() as s:
        s.add(Audit(username=uname, peran=peran, aksi=aksi, objek=objek, objek_id=str(objek_id), ket=ket[:300]))


def _aktor(u: User) -> dict:
    return {"id": u.id, "username": u.username, "nama": u.nama, "peran": u.peran, "wajib_ganti": u.wajib_ganti}


# ------------------------------------------------------------------ pengguna & login
def ada_user() -> bool:
    with db.sesi() as s:
        return s.scalar(select(func.count(User.id))) > 0


def _cek_sandi_baru(pw, username):
    m = keamanan.masalah_password(pw, username)
    if m:
        raise Gagal("Kata sandi " + ", ".join(m) + ".")


def _cek_username(u):
    u = u.strip().lower()
    if not (3 <= len(u) <= 30) or not all(c.isalnum() or c in "._-" for c in u):
        raise Gagal("Username 3-30 karakter: huruf, angka, titik, garis bawah, atau strip.")
    return u


def buat_user_pertama(username, nama, pw):
    """Hanya berfungsi bila belum ada pengguna sama sekali. Akun pertama = admin."""
    if ada_user():
        raise Gagal("Akun admin pertama sudah ada.")
    username = _cek_username(username)
    _cek_sandi_baru(pw, username)
    with db.sesi() as s:
        s.add(User(username=username, nama=nama.strip() or username, peran="admin", sandi=keamanan.hash_password(pw)))
    catat(username, "buat_admin_pertama", "user", username)


def masuk(username, pw) -> dict:
    uname = (username or "").strip().lower()
    with db.sesi() as s:
        u = s.scalar(select(User).where(User.username == uname))
        if u is None:
            keamanan.cek_password(pw or "", keamanan.hash_password("x"))   # samakan waktu proses
            catat(uname[:50] or "?", "login_gagal", "user", "", "username tidak dikenal")
            raise Gagal("Username atau kata sandi salah.")
        if u.terkunci_sampai and u.terkunci_sampai > datetime.now():
            sisa = int((u.terkunci_sampai - datetime.now()).total_seconds() // 60) + 1
            catat(uname, "login_ditolak", "user", u.id, "akun terkunci")
            raise Gagal(f"Akun terkunci sementara karena terlalu banyak percobaan gagal. Coba lagi {sisa} menit lagi.")
        if not u.aktif:
            catat(uname, "login_ditolak", "user", u.id, "akun nonaktif")
            raise Gagal("Akun ini dinonaktifkan. Hubungi admin.")
        if not keamanan.cek_password(pw or "", u.sandi):
            u.gagal += 1
            if u.gagal >= BATAS_GAGAL:
                u.terkunci_sampai = datetime.now() + timedelta(minutes=KUNCI_MENIT)
                u.gagal = 0
            ket = "terkunci" if u.terkunci_sampai and u.terkunci_sampai > datetime.now() else ""
            s.add(Audit(username=uname, peran=u.peran, aksi="login_gagal", objek="user", objek_id=str(u.id), ket=ket))
            s.commit()
            raise Gagal("Username atau kata sandi salah.")
        u.gagal, u.terkunci_sampai = 0, None
        a = _aktor(u)
    catat(a, "login", "user", a["id"])
    return a


def keluar(aktor, alasan="keluar"):
    catat(aktor, "logout" if alasan == "keluar" else "logout_otomatis", "user", aktor["id"])


def ganti_password(aktor, lama, baru):
    _cek_sandi_baru(baru, aktor["username"])
    with db.sesi() as s:
        u = s.get(User, aktor["id"])
        if not keamanan.cek_password(lama or "", u.sandi):
            raise Gagal("Kata sandi lama salah.")
        if keamanan.cek_password(baru, u.sandi):
            raise Gagal("Kata sandi baru harus berbeda dari yang lama.")
        u.sandi, u.wajib_ganti = keamanan.hash_password(baru), False
    catat(aktor, "ganti_sandi", "user", aktor["id"])


def daftar_user(aktor):
    _wajib(aktor, "kelola_user")
    with db.sesi() as s:
        return [{"id": u.id, "username": u.username, "nama": u.nama, "peran": u.peran, "aktif": u.aktif,
                 "terkunci": bool(u.terkunci_sampai and u.terkunci_sampai > datetime.now())}
                for u in s.scalars(select(User).order_by(User.username))]


def buat_user(aktor, username, nama, peran, pw_sementara):
    _wajib(aktor, "kelola_user")
    if peran not in PERAN:
        raise Gagal("Peran tidak dikenal.")
    username = _cek_username(username)
    _cek_sandi_baru(pw_sementara, username)
    with db.sesi() as s:
        if s.scalar(select(User).where(User.username == username)):
            raise Gagal("Username sudah dipakai.")
        u = User(username=username, nama=nama.strip() or username, peran=peran,
                 sandi=keamanan.hash_password(pw_sementara), wajib_ganti=True)
        s.add(u)
        s.flush()
        uid = u.id
    catat(aktor, "buat_user", "user", uid, f"peran={peran}")
    return uid


def _admin_aktif_lain(s, kecuali_id):
    return s.scalar(select(func.count(User.id)).where(User.peran == "admin", User.aktif.is_(True), User.id != kecuali_id)) > 0


def atur_user(aktor, user_id, peran=None, aktif=None):
    _wajib(aktor, "kelola_user")
    with db.sesi() as s:
        u = s.get(User, user_id)
        if u is None:
            raise Gagal("Pengguna tidak ditemukan.")
        ubah_peran = peran is not None and peran != u.peran
        nonaktif = aktif is False and u.aktif
        if (ubah_peran and u.peran == "admin" or nonaktif and u.peran == "admin") and not _admin_aktif_lain(s, u.id):
            raise Gagal("Harus tersisa minimal satu admin aktif.")
        if peran is not None:
            if peran not in PERAN:
                raise Gagal("Peran tidak dikenal.")
            u.peran = peran
        if aktif is not None:
            u.aktif = aktif
            if aktif:
                u.gagal, u.terkunci_sampai = 0, None
    catat(aktor, "atur_user", "user", user_id, f"peran={peran} aktif={aktif}")


def reset_password(aktor, user_id, pw_sementara):
    _wajib(aktor, "kelola_user")
    with db.sesi() as s:
        u = s.get(User, user_id)
        if u is None:
            raise Gagal("Pengguna tidak ditemukan.")
        _cek_sandi_baru(pw_sementara, u.username)
        u.sandi, u.wajib_ganti, u.gagal, u.terkunci_sampai = keamanan.hash_password(pw_sementara), True, 0, None
    catat(aktor, "reset_sandi", "user", user_id)


# ------------------------------------------------------------------ pengaturan
def get_pengaturan(kunci, default=""):
    with db.sesi() as s:
        p = s.get(Pengaturan, kunci)
        return p.nilai if p else default


def set_pengaturan(aktor, kunci, nilai):
    _wajib(aktor, "kelola_user")
    with db.sesi() as s:
        p = s.get(Pengaturan, kunci)
        if p:
            p.nilai = str(nilai)
        else:
            s.add(Pengaturan(kunci=kunci, nilai=str(nilai)))
    catat(aktor, "atur_pengaturan", "pengaturan", kunci, f"nilai={nilai}")


def _masa_simpan_default(tgl_periksa):
    try:
        tahun = int(get_pengaturan("masa_simpan_tahun", "0") or 0)
    except ValueError:
        tahun = 0
    if tahun <= 0:
        return None
    try:
        y, m, d = (int(x) for x in str(tgl_periksa).split("-"))
        awal = date(y, m, d)
    except Exception:
        awal = date.today()
    try:
        return awal.replace(year=awal.year + tahun)
    except ValueError:                            # 29 Februari
        return awal.replace(year=awal.year + tahun, day=28)


# ------------------------------------------------------------------ pemeriksaan
def _ringkas(p: Pemeriksaan) -> dict:
    return {"id": p.id, "nama": p.nama, "no_rm": p.no_rm, "tgl_periksa": p.tgl_periksa, "perusahaan": p.perusahaan,
            "status": p.status, "masa_simpan_sampai": p.masa_simpan_sampai, "diubah_pada": p.diubah_pada,
            "diubah_oleh": p.diubah_oleh or p.dibuat_oleh, "dihapus": p.dihapus}


def _meta(data):
    i = data.get("identitas", {}) if isinstance(data, dict) else {}
    return (str(i.get("nama", "")).strip(), str(i.get("no_pendaftaran", "")).strip(),
            str(i.get("tgl_periksa", "") or ""), str(i.get("perusahaan", "")).strip())


def cek_duplikat(aktor, data, kecuali_id=None):
    """Id pemeriksaan lain dengan No. RM dan tanggal periksa yang sama (bukan yang dihapus)."""
    _wajib(aktor, "lihat")
    nama, rm, tgl, _ = _meta(data)
    if not rm or not tgl:
        return []
    with db.sesi() as s:
        q = select(Pemeriksaan.id).where(Pemeriksaan.no_rm == rm, Pemeriksaan.tgl_periksa == tgl,
                                         Pemeriksaan.dihapus.is_(False))
        if kecuali_id:
            q = q.where(Pemeriksaan.id != kecuali_id)
        return list(s.scalars(q))


def simpan_pemeriksaan(aktor, data, id=None) -> dict:
    nama, rm, tgl, per = _meta(data)
    if not nama:
        raise Gagal("Nama pasien wajib diisi.")
    if not tgl:
        raise Gagal("Tanggal pemeriksaan wajib diisi.")
    with db.sesi() as s:
        if id is None:
            _wajib(aktor, "buat")
            p = Pemeriksaan(nama=nama, no_rm=rm, tgl_periksa=tgl, perusahaan=per, status="draft",
                            data=keamanan.enkripsi(data), masa_simpan_sampai=_masa_simpan_default(tgl),
                            dibuat_oleh=aktor["username"])
            s.add(p)
            aksi = "buat"
        else:
            _wajib(aktor, "ubah")
            p = s.get(Pemeriksaan, id)
            if p is None or p.dihapus:
                raise Gagal("Data tidak ditemukan.")
            if p.status == "final":
                raise Gagal("Data sudah FINAL. Buka kembali dulu (dokter/admin) sebelum mengubah.")
            p.nama, p.no_rm, p.tgl_periksa, p.perusahaan = nama, rm, tgl, per
            p.data = keamanan.enkripsi(data)
            p.diubah_oleh, p.diubah_pada = aktor["username"], datetime.now()
            aksi = "ubah"
        s.flush()
        hasil = _ringkas(p)
    catat(aktor, aksi, "pemeriksaan", hasil["id"])
    return hasil


def ambil(aktor, id) -> dict:
    _wajib(aktor, "lihat")
    with db.sesi() as s:
        p = s.get(Pemeriksaan, id)
        if p is None or (p.dihapus and not boleh(aktor, "hapus")):
            raise Gagal("Data tidak ditemukan.")
        r = _ringkas(p)
        r["data"] = keamanan.dekripsi(p.data)
    catat(aktor, "lihat", "pemeriksaan", id)
    return r


def _esc(t):
    return t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def cari(aktor, q="", status=None, dari=None, sampai=None, kedaluwarsa=False, terhapus=False, batas=300):
    _wajib(aktor, "lihat")
    if terhapus and not boleh(aktor, "hapus"):
        raise Gagal("Hanya admin yang boleh melihat data terhapus.")
    with db.sesi() as s:
        st_ = select(Pemeriksaan).where(Pemeriksaan.dihapus.is_(bool(terhapus)))
        if q.strip():
            like = f"%{_esc(q.strip().lower())}%"
            st_ = st_.where(or_(func.lower(Pemeriksaan.nama).like(like, escape="\\"),
                                func.lower(Pemeriksaan.no_rm).like(like, escape="\\"),
                                func.lower(Pemeriksaan.perusahaan).like(like, escape="\\")))
        if status in ("draft", "final"):
            st_ = st_.where(Pemeriksaan.status == status)
        if dari:
            st_ = st_.where(Pemeriksaan.tgl_periksa >= dari.isoformat())
        if sampai:
            st_ = st_.where(Pemeriksaan.tgl_periksa <= sampai.isoformat())
        if kedaluwarsa:
            st_ = st_.where(Pemeriksaan.masa_simpan_sampai.is_not(None), Pemeriksaan.masa_simpan_sampai < date.today())
        st_ = st_.order_by(Pemeriksaan.diubah_pada.desc()).limit(batas)
        return [_ringkas(p) for p in s.scalars(st_)]


def set_final(aktor, ids, final=True):
    _wajib(aktor, "final" if final else "buka_final")
    n = 0
    with db.sesi() as s:
        for i in ids:
            p = s.get(Pemeriksaan, i)
            if p and not p.dihapus and p.status != ("final" if final else "draft"):
                p.status = "final" if final else "draft"
                p.diubah_oleh, p.diubah_pada = aktor["username"], datetime.now()
                n += 1
    for i in ids:
        catat(aktor, "final" if final else "buka_final", "pemeriksaan", i)
    return n


def atur_masa_simpan(aktor, ids, tanggal):
    """tanggal=None -> tanpa batas waktu."""
    _wajib(aktor, "masa_simpan")
    with db.sesi() as s:
        for i in ids:
            p = s.get(Pemeriksaan, i)
            if p and not p.dihapus:
                p.masa_simpan_sampai = tanggal
    for i in ids:
        catat(aktor, "atur_masa_simpan", "pemeriksaan", i, f"sampai={tanggal or 'tanpa batas'}")


def hapus(aktor, ids):
    _wajib(aktor, "hapus")
    with db.sesi() as s:
        for i in ids:
            p = s.get(Pemeriksaan, i)
            if p and not p.dihapus:
                p.dihapus, p.dihapus_pada = True, datetime.now()
    for i in ids:
        catat(aktor, "hapus", "pemeriksaan", i)


def pulihkan(aktor, ids):
    _wajib(aktor, "hapus")
    with db.sesi() as s:
        for i in ids:
            p = s.get(Pemeriksaan, i)
            if p and p.dihapus:
                p.dihapus, p.dihapus_pada = False, None
    for i in ids:
        catat(aktor, "pulihkan", "pemeriksaan", i)


def purge(aktor, ids):
    """Hapus PERMANEN. Hanya data yang sudah ditandai terhapus ATAU sudah lewat masa simpan."""
    _wajib(aktor, "purge")
    dihapus = []
    with db.sesi() as s:
        for i in ids:
            p = s.get(Pemeriksaan, i)
            if p is None:
                continue
            lewat = p.masa_simpan_sampai is not None and p.masa_simpan_sampai < date.today()
            if p.dihapus or lewat:
                s.delete(p)
                dihapus.append(i)
    for i in dihapus:
        catat(aktor, "purge", "pemeriksaan", i)
    return dihapus


def catat_cetak(aktor, ids, kode_list):
    _wajib(aktor, "cetak")
    for i in ids:
        catat(aktor, "cetak", "pemeriksaan", i, "perusahaan=" + ",".join(kode_list))


def catat_ekspor_json(aktor, id_=""):
    _wajib(aktor, "ekspor_json")
    catat(aktor, "ekspor_json", "pemeriksaan", id_)


def ringkasan(aktor) -> dict:
    """Angka ringkas untuk dashboard dan lonceng notifikasi (tanpa membuka isi pemeriksaan)."""
    _wajib(aktor, "lihat")
    hari_ini = datetime.combine(date.today(), datetime.min.time())
    with db.sesi() as s:
        ada = Pemeriksaan.dihapus.is_(False)
        hitung = lambda *w: s.scalar(select(func.count(Pemeriksaan.id)).where(ada, *w)) or 0
        terbaru = [_ringkas(p) for p in s.scalars(select(Pemeriksaan).where(ada).order_by(Pemeriksaan.diubah_pada.desc()).limit(6))]
        return {"total": hitung(), "draft": hitung(Pemeriksaan.status == "draft"), "final": hitung(Pemeriksaan.status == "final"),
                "hari_ini": hitung(Pemeriksaan.diubah_pada >= hari_ini),
                "lewat": hitung(Pemeriksaan.masa_simpan_sampai.is_not(None), Pemeriksaan.masa_simpan_sampai < date.today()),
                "terbaru": terbaru}


# ------------------------------------------------------------------ audit
def daftar_audit(aktor, username="", aksi="", dari=None, sampai=None, batas=1000):
    _wajib(aktor, "audit")
    with db.sesi() as s:
        q = select(Audit)
        if username.strip():
            q = q.where(Audit.username == username.strip().lower())
        if aksi:
            q = q.where(Audit.aksi == aksi)
        if dari:
            q = q.where(Audit.waktu >= datetime.combine(dari, datetime.min.time()))
        if sampai:
            q = q.where(Audit.waktu < datetime.combine(sampai + timedelta(days=1), datetime.min.time()))
        q = q.order_by(Audit.id.desc()).limit(batas)
        return [{"waktu": a.waktu.strftime("%Y-%m-%d %H:%M:%S"), "username": a.username, "peran": a.peran,
                 "aksi": a.aksi, "objek": a.objek, "objek_id": a.objek_id, "ket": a.ket} for a in s.scalars(q)]


def audit_csv(baris) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["waktu", "username", "peran", "aksi", "objek", "objek_id", "ket"])
    w.writeheader()
    w.writerows(baris)
    return buf.getvalue().encode("utf-8-sig")
