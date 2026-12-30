"""Kata sandi (scrypt) dan enkripsi isi data pemeriksaan (Fernet = AES-128-CBC + HMAC).

Kunci enkripsi: variabel lingkungan MCU_KUNCI, atau file data/kunci.key (dibuat otomatis saat pertama jalan).
KUNCI HILANG = DATA TIDAK BISA DIBUKA LAGI. Simpan salinannya terpisah dari database."""
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError as e:                                   # pragma: no cover
    raise SystemExit("Paket 'cryptography' belum terpasang. Jalankan: python -m pip install cryptography") from e

DATA = Path(__file__).resolve().parent.parent / "data"
_N, _R, _P = 2 ** 14, 8, 1


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${h.hex()}"


def cek_password(pw: str, tersimpan: str) -> bool:
    try:
        _, n, r, p, salt, h = tersimpan.split("$")
        calc = hashlib.scrypt(pw.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc, bytes.fromhex(h))
    except Exception:
        return False


def masalah_password(pw: str, username: str = "") -> list:
    """Daftar kekurangan kata sandi (kosong = memenuhi syarat)."""
    m = []
    if len(pw) < 10:
        m.append("minimal 10 karakter")
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        m.append("harus berisi huruf dan angka")
    if username and username.lower() in pw.lower():
        m.append("tidak boleh mengandung username")
    if pw.lower() in {"password123", "1234567890", "qwerty12345", "admin12345"}:
        m.append("terlalu mudah ditebak")
    return m


# ------------------------------------------------------------------ enkripsi
_fernet = None
kunci_baru_dibuat = False


def _muat_fernet():
    global _fernet, kunci_baru_dibuat
    if _fernet is not None:
        return _fernet
    kunci = os.environ.get("MCU_KUNCI", "").strip().encode()
    if not kunci:
        f = DATA / "kunci.key"
        if f.exists():
            kunci = f.read_bytes().strip()
        else:
            DATA.mkdir(exist_ok=True)
            kunci = Fernet.generate_key()
            fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(kunci)
            kunci_baru_dibuat = True
    _fernet = Fernet(kunci)
    return _fernet


def enkripsi(obj) -> str:
    return _muat_fernet().encrypt(json.dumps(obj, ensure_ascii=False).encode("utf-8")).decode("ascii")


def dekripsi(token: str):
    try:
        return json.loads(_muat_fernet().decrypt(token.encode("ascii")).decode("utf-8"))
    except InvalidToken as e:
        raise ValueError("Data tidak bisa dibuka: kunci enkripsi tidak cocok atau data rusak.") from e
