"""Model database (SQLAlchemy). SQLite secara bawaan; pindah ke PostgreSQL cukup dengan variabel lingkungan
MCU_DB_URL, mis.  postgresql+psycopg://user:sandi@server/mcu   (perlu: pip install psycopg[binary])."""
import os
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATA = Path(__file__).resolve().parent.parent / "data"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    nama: Mapped[str] = mapped_column(String(100))
    peran: Mapped[str] = mapped_column(String(20))              # admin | dokter | petugas
    sandi: Mapped[str] = mapped_column(String(300))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    gagal: Mapped[int] = mapped_column(Integer, default=0)
    terkunci_sampai: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    wajib_ganti: Mapped[bool] = mapped_column(Boolean, default=False)
    dibuat: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Pemeriksaan(Base):
    __tablename__ = "pemeriksaan"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # kolom pencarian (tidak terenkripsi): nama dan nomor RM tetap terbaca bila file database dibuka langsung
    nama: Mapped[str] = mapped_column(String(150), index=True)
    no_rm: Mapped[str] = mapped_column(String(50), default="", index=True)
    tgl_periksa: Mapped[str] = mapped_column(String(10), default="")
    perusahaan: Mapped[str] = mapped_column(String(150), default="")
    status: Mapped[str] = mapped_column(String(10), default="draft")   # draft | final
    data: Mapped[str] = mapped_column(Text)                            # isi pemeriksaan, TERENKRIPSI
    masa_simpan_sampai: Mapped[date | None] = mapped_column(Date, nullable=True)   # kosong = tanpa batas
    dibuat_oleh: Mapped[str] = mapped_column(String(50))
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    diubah_oleh: Mapped[str] = mapped_column(String(50), default="")
    diubah_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    dihapus: Mapped[bool] = mapped_column(Boolean, default=False)
    dihapus_pada: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    username: Mapped[str] = mapped_column(String(50), index=True)
    peran: Mapped[str] = mapped_column(String(20), default="")
    aksi: Mapped[str] = mapped_column(String(30), index=True)
    objek: Mapped[str] = mapped_column(String(30), default="")
    objek_id: Mapped[str] = mapped_column(String(200), default="")      # id saja; JANGAN isi nama pasien
    ket: Mapped[str] = mapped_column(String(300), default="")


class Pengaturan(Base):
    __tablename__ = "pengaturan"
    kunci: Mapped[str] = mapped_column(String(50), primary_key=True)
    nilai: Mapped[str] = mapped_column(String(200), default="")


_engine = None
_Sesi = None


def init(url: str | None = None):
    """Buat koneksi dan tabel (aman dipanggil berulang)."""
    global _engine, _Sesi
    if _engine is not None and url is None:
        return
    url = url or os.environ.get("MCU_DB_URL")
    if not url:
        DATA.mkdir(exist_ok=True)
        url = f"sqlite:///{DATA / 'mcu.db'}"
    kw = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    _engine = create_engine(url, **kw)
    Base.metadata.create_all(_engine)
    _Sesi = sessionmaker(_engine, expire_on_commit=False)


@contextmanager
def sesi():
    init()
    s = _Sesi()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
