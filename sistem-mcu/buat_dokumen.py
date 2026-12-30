"""Pemakaian:  python buat_dokumen.py data/contoh_pasien.json [EP PHM]"""
import json, sys
from mcu.generator import buat_semua

data = json.load(open(sys.argv[1], encoding="utf-8"))
for p in buat_semua(data, sys.argv[2:] or None):
    print("Dibuat:", p)
