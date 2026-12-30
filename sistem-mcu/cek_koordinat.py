import fitz  # pymupdf


def buat_pdf_grid(path_asli, path_keluar):
    doc = fitz.open(path_asli)
    for page in doc:
        w, h = page.rect.width, page.rect.height

        # Gambar garis vertikal setiap 50 poin (dan tipis tiap 10 poin)
        for x in range(0, int(w) + 1, 10):
            tebal = 0.6 if x % 50 == 0 else 0.25
            warna = (1, 0, 0) if x % 50 == 0 else (0.85, 0.85, 0.85)
            page.draw_line((x, 0), (x, h), color=warna, width=tebal)
            if x % 50 == 0:
                page.insert_text((x + 2, 12), str(x), fontsize=7, color=(1, 0, 0))
                page.insert_text((x + 2, h - 4), str(x), fontsize=7, color=(1, 0, 0))

        # Gambar garis horizontal setiap 50 poin (dan tipis tiap 10 poin)
        for y in range(0, int(h) + 1, 10):
            tebal = 0.6 if y % 50 == 0 else 0.25
            warna = (0, 0, 1) if y % 50 == 0 else (0.85, 0.85, 0.85)
            page.draw_line((0, y), (w, y), color=warna, width=tebal)
            if y % 50 == 0:
                page.insert_text((2, y - 2), str(y), fontsize=7, color=(0, 0, 1))
                page.insert_text((w - 20, y - 2), str(y), fontsize=7, color=(0, 0, 1))

    doc.save(path_keluar)
    doc.close()
    print(f"Grid selesai dibuat: {path_keluar}")


# Jalankan untuk ketiga template
buat_pdf_grid("templates/EP 1.pdf", "GRID_EP.pdf")
buat_pdf_grid("templates/Pertamina Hulu Mahakam.pdf", "GRID_PHM.pdf")
buat_pdf_grid("templates/PHR.pdf", "GRID_PHR.pdf")