# Pemetaan kolom Excel 'Report MCU Pertamina' -> form MCU

Dibuat otomatis dari `mcu/pertamina.py`. Bila ada beberapa kolom ke satu tujuan, kolom yang
pertama berisi nilai yang dipakai.

## Pindah apa adanya

| Kolom Excel | Tujuan di form |
|---|---|
| Nama | `identitas.nama` |
| Tanggal Lahir | `identitas.tgl_lahir` |
| Jenis Kelamin | `identitas.jk` |
| No RM | `identitas.no_pendaftaran` |
| No Rekam Medis | `identitas.no_pendaftaran` |
| No Reg | `identitas.no_pendaftaran` |
| Direktorat | `identitas.perusahaan` |
| Entitas | `identitas.perusahaan` |
| Jabatan | `identitas.jabatan` |
| UraianSingkatPekerjaan | `identitas.objek_pekerjaan` |
| LokasiKerja | `identitas.lokasi_kerja` |
| TglMCU | `identitas.tgl_periksa` |
| LokasiMCU | `identitas.lokasi_pemeriksaan` |
| NamaDokter | `identitas.dokter` |
| Kesadaran | `vital.kesadaran` |
| TDSistole | `vital.td_sis` |
| TDDiastole | `vital.td_dia` |
| Nadi | `vital.nadi` |
| Pernafasan | `vital.napas` |
| Suhu Badan | `vital.suhu` |
| BB | `vital.bb` |
| TB | `vital.tb` |
| LP (Lingkar Pinggang) | `vital.lingkar_perut` |
| Status Psikologis (SRQ29) | `mental.psikologis` |
| Status Mentalis | `mental.psikologis` |
| AVOD | `fisik.visus.od` |
| AVOS | `fisik.visus.os` |
| Buta Warna | `fisik.buta_warna.ket` |
| TestIshihara | `fisik.buta_warna.ket` |
| Leher | `fisik.leher.ket` |
| HB | `lab.darah.hb` |
| Hematokrit | `lab.darah.ht` |
| Leukosit | `lab.darah.leu` |
| LED | `lab.darah.led` |
| Trombosit | `lab.darah.trombo` |
| Basofil | `lab.darah.baso` |
| Eosinofil | `lab.darah.eos` |
| Segmen | `lab.darah.neu` |
| Limfosit | `lab.darah.lim` |
| Monosit | `lab.darah.mono` |
| GulaDarahPuasa | `lab.kimia.gdp` |
| GulaDarah2jamPP | `lab.kimia.gd2pp` |
| Hba1c | `lab.kimia.hba1c` |
| KolesterolTotal | `lab.kimia.kol` |
| HDL | `lab.kimia.hdl` |
| LDL | `lab.kimia.ldl` |
| Trigliserida | `lab.kimia.tg` |
| Ureum | `lab.kimia.ureum` |
| Kreatinin | `lab.kimia.kreatinin` |
| AsamUrat | `lab.kimia.asam_urat` |
| BillTotal | `lab.kimia.bil_total` |
| SGOT | `lab.kimia.sgot` |
| SGPT | `lab.kimia.sgpt` |
| ALKFospat | `lab.kimia.alp` |
| Kolinesterase | `lab.kimia.kolinesterase` |
| HbsAg | `lab.kimia.hbsag` |
| PH Urine | `lab.urin.ph` |
| Protein | `lab.urin.protein` |
| ReduksiN | `lab.urin.reduksi` |
| ReduksiPP | `lab.urin.reduksi` |
| Bilirubin | `lab.urin.bilirubin` |
| Urobilinogen | `lab.urin.urobilinogen` |
| SelEpithel | `lab.urin.epitel` |
| LeukositUrine | `lab.urin.lu` |
| EritrositUrine | `lab.urin.eu` |
| Silinder | `lab.urin.sldr` |
| Bakteri | `lab.urin.bakteri` |
| Jamur | `lab.urin.jamur` |
| Kristal | `lab.urin.kristal` |
| TreadmillTest | `penunjang.treadmill` |
| USG Abdomen | `penunjang.usg` |
| Spirometri | `penunjang.spiro_kesimpulan` |
| Audiometri | `penunjang.audiometri.kesimpulan` |
| StatusKebugaran | `penunjang.kebugaran_hasil` |
| Status Kebugaran Napfa | `penunjang.kebugaran_hasil` |
| Framingham | `penunjang.framingham` |
| Risiko Cardiovascular (SKJ) | `penunjang.skor_kv_jakarta` |
| KesimpulanDerajatKesehatan | `kesimpulan.derajat` |
| Kesimpulan1 | `kesimpulan.penjelasan_kelainan` (ditambahkan ke daftar) |
| Kesimpulan2 | `kesimpulan.penjelasan_kelainan` (ditambahkan ke daftar) |
| Kesimpulan3 | `kesimpulan.penjelasan_kelainan` (ditambahkan ke daftar) |
| Saran1 | `kesimpulan.saran` (ditambahkan ke daftar) |
| Saran2 | `kesimpulan.saran` (ditambahkan ke daftar) |
| Saran3 | `kesimpulan.saran` (ditambahkan ke daftar) |
| AD 500 | `penunjang.audiometri.ad.500` |
| AS 500 | `penunjang.audiometri.as.500` |
| AD 1000 | `penunjang.audiometri.ad.1000` |
| AS 1000 | `penunjang.audiometri.as.1000` |
| AD 2000 | `penunjang.audiometri.ad.2000` |
| AS 2000 | `penunjang.audiometri.as.2000` |
| AD 3000 | `penunjang.audiometri.ad.3000` |
| AS 3000 | `penunjang.audiometri.as.3000` |
| AD 4000 | `penunjang.audiometri.ad.4000` |
| AS 4000 | `penunjang.audiometri.as.4000` |
| AD 6000 | `penunjang.audiometri.ad.6000` |
| AS 6000 | `penunjang.audiometri.as.6000` |
| AD 8000 | `penunjang.audiometri.ad.8000` |
| AS 8000 | `penunjang.audiometri.as.8000` |

## Teks bebas -> status Normal/Tidak normal + keterangan

Teks yang jelas normal (`Normal`, `Dalam batas normal`, `Tidak ada kelainan`, `NSR`, atau kalimat pendek berisi 'normal' tanpa negasi/penyerta) menjadi Normal. Teks lain yang tidak kosong masuk ke keterangan dan dicatat sebagai info per pasien; statusnya dibiarkan kosong (dokter menilai) atau dibaca Tidak normal, sesuai pilihan saat unggah.

| Kolom Excel | Field form |
|---|---|
| Kepala | fisik.kepala |
| Mulut | fisik.gigi_mulut |
| Tonsil | fisik.tonsil |
| Pharynx | fisik.pharynx |
| Jantung | fisik.jantung |
| ParuParu | fisik.paru |
| Hepar | fisik.hepar |
| Lien | fisik.lien |
| Kulit | fisik.kulit |
| Haemorhoid | fisik.haemorhoid |
| Tulang Belakang | fisik.tulang_belakang |
| ReflekFisiologis | fisik.refleks_fisiologis |
| ReflekPatologis | fisik.refleks_patologis |
| Extremitas | fisik.ekstremitas_atas, fisik.ekstremitas_bawah |
| Telinga | fisik.telinga_kiri, fisik.telinga_kanan |
| Hidung | fisik.hidung |
| Penglihatan | fisik.visus.ok |
| EKG | `penunjang.ekg` + `penunjang.ekg_ok` |
| ToraksFoto | `penunjang.thorax` + `penunjang.thorax_ok` |

## Kategori kelaikan

`KesimpulanKelaikanKerja` (cadangan: `Kesimpulan Fit`) -> kelaikan 1-5: berisi angka 1-5 dipakai langsung; 'unfit/tidak laik' + 'sementara' = 4; 'unfit/tidak laik' = 5; 'pembatasan/penyesuaian' = 3; 'catatan' = 2; 'fit/laik' = 1. Tidak terbaca -> dikosongkan dan diberi catatan.

## Feses (6 sel PHM, ditulis berlabel)

| Sel PHM | Kolom Excel |
|---|---|
| feses_57 (Konsistensi) | Konsistensi |
| feses_58 (Warna) | WarnaFaeces |
| feses_61 (Eritrosit) | EritrositFaeces |
| feses_63 (Leukosit) | LeukositFaeces |
| feses_64 (Amuba/Protozoa) | AmubaProtozoa |
| feses_65 (Telur cacing) | TelorCacing |

## Tidak diisi (sengaja)

- Status mental per butir (7 butir), risiko EP, status laboratorium keseluruhan, Romberg/Lasseque, anemis/ikterik/sianosis, pupil: tidak ada padanan di Excel, tetap diisi dokter di form.
- Kolom Excel lain yang tidak punya tempat di dokumen EP/PHM diabaikan (daftar ditampilkan saat unggah).
