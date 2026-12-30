# Sistem Input Trak MCU

Satu input pemeriksaan -> dokumen Word untuk tiap perusahaan (EP, PHM), dengan penyimpanan database,
login per peran, log audit, dan masa simpan.

## Menjalankan
    python -m pip install -r requirements.txt
    streamlit run app.py
Pertama kali dibuka, aplikasi meminta Anda membuat **akun admin** (tidak ada kata sandi bawaan).
Admin lalu menambah akun dokter dan petugas di menu **Admin**.

## Tampilan
- Menu samping: Dashboard, Pemeriksaan, Data Pasien (bawah: Akun Saya, Pengaturan Admin, kartu pengguna). Bilah atas: pencarian pasien, tanggal, lonceng.
- **Pemeriksaan** berupa 5 langkah (Data Pasien, Tanda Vital, Pemeriksaan Fisik, Laboratorium, Kesimpulan). Klik langkah di atas atau pakai Kembali/Lanjut. Isian tidak hilang saat pindah langkah atau pindah halaman. Panel kanan menampilkan informasi pasien dan hal yang belum lengkap.
- Nama aplikasi dan warna diatur di `mcu/tampilan.py` (NAMA_APLIKASI, variabel warna di bagian CSS) dan `.streamlit/config.toml`.
- Tidak ada font atau skrip dari internet; semuanya lokal.

## Peran
| | Petugas | Dokter | Admin |
|---|---|---|---|
| Isi, ubah, simpan data (selama draft), buat dokumen | ya | ya | ya |
| Tandai FINAL / buka kembali | - | ya | ya |
| Atur masa simpan | - | ya | ya |
| Hapus (dapat dipulihkan), hapus permanen, kelola pengguna, log audit, ekspor JSON | - | - | ya |

Data berstatus **FINAL** terkunci (hanya baca) sampai dokter/admin membukanya kembali.

## Keamanan yang sudah ada
- Kata sandi disimpan sebagai hash scrypt; minimal 10 karakter, huruf dan angka; akun terkunci 15 menit setelah 5 kali salah.
- Akun baru/reset wajib ganti kata sandi saat pertama masuk. Sesi otomatis keluar setelah 30 menit tidak aktif.
- Isi pemeriksaan di database **terenkripsi** (AES via Fernet). Kunci: `data/kunci.key` (dibuat otomatis) atau variabel `MCU_KUNCI`.
  **Salin file kunci ke tempat terpisah. Kunci hilang = data tidak bisa dibuka.**
- Nama dan No. RM tersimpan tidak terenkripsi (untuk pencarian). Aktifkan BitLocker dan batasi akses folder `data/`.
- Log audit mencatat login, lihat, ubah, final, cetak, hapus, ekspor; hanya memuat ID, bukan nama atau isi pemeriksaan.
- Dokumen Word dibuat di memori; tidak ada berkas pasien yang tertinggal di disk.
- Server hanya menerima koneksi dari komputer ini (`.streamlit/config.toml`).

## Belum ada / perlu dibahas dengan IT RSPB
- Pemakaian bersama lewat jaringan RS: perlu HTTPS, server, dan database PostgreSQL
  (`MCU_DB_URL=postgresql+psycopg://...`). Strukturnya sudah siap dipindah.
- Cadangan otomatis `data/mcu.db`, kebijakan keamanan informasi RS, dan izin penyimpanan data pasien di sistem baru.
- Lama masa simpan: atur di Admin > Penyimpanan setelah dipastikan ke unit Rekam Medis / bagian hukum.

## Struktur
    app.py            login, sesi, menu samping, bilah atas
    halaman/          dashboard.py, form.py (wizard 5 langkah), data.py, admin.py, akun.py
    mcu/tampilan.py   tema CSS dan potongan HTML
    mcu/              db.py, keamanan.py, layanan.py (izin + audit), konteks.py, generator.py, excel.py, pertamina.py
    templates/        template Word EP dan PHM ber-penanda
    tests/            uji_layanan.py, uji_ui.py   (python tests/uji_layanan.py)

## Catatan perbaikan sebelumnya
- Tanggal `yyyymmdd`, baris isian manual di bawah data, pemetaan Perusahaan/No RM, aturan "Atas : Normal, Bawah : Normal".
- Radio Normal/Tidak normal tanpa "—"; keterangan hanya muncul saat Tidak normal (atau ada teks dari sistem).
