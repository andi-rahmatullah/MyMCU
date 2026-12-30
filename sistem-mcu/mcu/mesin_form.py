"""Mesin pembantu widget formulir MCU: pendaftaran field, muat data, dan kumpul hasil."""
from datetime import date
import streamlit as st

KOSONG = object()
TRI = ["Normal", "Tidak normal"]
_TRI_ENC = {True: "Normal", False: "Tidak normal"}
_TRI_DEC = {"Normal": True, "Tidak normal": False}


class MesinForm:
    """Mengelola pendaftaran setiap kotak input agar datanya otomatis terkumpul."""

    def __init__(self, disabled: bool = False):
        self.disabled = disabled
        self.reg = []  # Menyimpan daftar (path, encoder, decoder)

    @staticmethod
    def _ke_tanggal(iso):
        try:
            y, m, d = (int(x) for x in str(iso).split("-"))
            return date(y, m, d)
        except Exception:
            return None

    @staticmethod
    def _ambil_nilai(d, path):
        for p in path.split("."):
            if not isinstance(d, dict) or p not in d:
                return KOSONG
            d = d[p]
        return d

    @staticmethod
    def _ke_teks(v):
        return "" if v is None else str(v)

    def _siapkan(self, path, enc, dec, default):
        """Daftarkan widget; isi dari data yang sedang dimuat atau nilai awal."""
        self.reg.append((path, enc, dec))
        muat = st.session_state.get("_muat")
        if muat is not None:
            v = self._ambil_nilai(muat, path)
            st.session_state[path] = default if v is KOSONG else enc(v)
        else:
            st.session_state.setdefault(path, default)

    # --- Jenis-jenis Kotak Input ---

    def teks(self, label, path, default="", **kw):
        self._siapkan(path, self._ke_teks, lambda s: s, default)
        return st.text_input(label, key=path, disabled=self.disabled, **kw)

    def area(self, label, path, default="", tinggi=90, **kw):
        self._siapkan(path, self._ke_teks, lambda s: s, default)
        return st.text_area(label, key=path, height=tinggi, disabled=self.disabled, **kw)

    def daftar(self, label, path, tinggi=110, **kw):
        """Satu baris teks = satu item dalam list."""
        enc = lambda v: "\n".join(map(str, v)) if isinstance(v, list) else self._ke_teks(v)
        dec = lambda s: [x.strip() for x in s.splitlines() if x.strip()]
        self._siapkan(path, enc, dec, "")
        return st.text_area(label, key=path, height=tinggi, disabled=self.disabled, **kw)

    def tanggal(self, label, path, **kw):
        self._siapkan(path, self._ke_tanggal, lambda s: s.isoformat() if s else "", None)
        return st.date_input(
            label, value=None, key=path, format="DD/MM/YYYY",
            min_value=date(1930, 1, 1), max_value=date(2100, 12, 31),
            disabled=self.disabled, **kw
        )

    def tri(self, label, path, **kw):
        """Pilihan radio Normal / Tidak normal."""
        self._siapkan(path, lambda v: _TRI_ENC.get(v), lambda s: _TRI_DEC.get(s), None)
        return st.radio(label, TRI, key=path, horizontal=True, index=None, disabled=self.disabled, **kw)

    def ket_bersyarat(self, label, ok_path, ket_path, **kw):
        """Kolom keterangan hanya muncul jika 'Tidak normal' dipilih atau sudah ada teks."""
        muat = st.session_state.get("_muat")
        if muat is not None:
            v = self._ambil_nilai(muat, ket_path)
            st.session_state[ket_path] = "" if v is KOSONG else self._ke_teks(v)
        elif ket_path in st.session_state:
            st.session_state[ket_path] = st.session_state[ket_path]

        ok = st.session_state.get(ok_path)
        ada_teks = bool(str(st.session_state.get(ket_path) or "").strip())
        if ok == "Tidak normal" or (ok is None and ada_teks):
            return self.teks(label, ket_path, **kw)
        return None

    def pilih(self, label, path, opsi, default_kosong=False, **kw):
        """Dropdown pilihan dari dictionary {nilai_data: label_tampil}."""
        balik = {lbl: v for v, lbl in opsi.items()}
        daftar_label = list(opsi.values())

        if default_kosong:
            self._siapkan(path, lambda v: opsi.get(v, None), lambda s: balik.get(s, ""), None)
            return st.selectbox(
                label, daftar_label, key=path, index=None,
                placeholder="— Pilih —", disabled=self.disabled, **kw
            )

        first = next(iter(opsi.values()))
        self._siapkan(path, lambda v: opsi.get(v, first), lambda s: balik[s], first)
        return st.selectbox(label, daftar_label, key=path, disabled=self.disabled, **kw)

    def kumpulkan(self):
        """Kumpulkan seluruh isi kotak input menjadi struktur dictionary pasien."""
        d = {}
        for path, _enc, dec in self.reg:
            *dirs, leaf = path.split(".")
            cur = d
            for p in dirs:
                cur = cur.setdefault(p, {})
            cur[leaf] = dec(st.session_state[path])
        return d