**🌐 Bahasa:** [English](./README.md) | [中文](./README.zh-CN.md) | **Bahasa Indonesia**

# Automated Cell Counter 🧬

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://automated-cell-counter-graenvao.streamlit.app/)

Proyek ini menggunakan OpenCV dan scikit-image untuk mensegmentasi dan menghitung inti sel dalam gambar mikroskop fluoresensi. Pipeline ini memproses satu TIFF 16-bit dan mengekspor overlay garis tepi serta pengukuran per inti sel. Sampel berasal dari kanal DNA pada skrining pencitraan sel U2OS. [Dataset BBBC039](https://bbbc.broadinstitute.org/BBBC039)

---

## Struktur Proyek

| Path | Isi |
| --- | --- |
| `scripts/` | Lima skrip Python bernomor, dijalankan secara berurutan |
| `requirements.txt` | Dependensi Python langsung yang disematkan pada versi yang telah diuji |
| `data/` | Gambar input lokal, termasuk `sample_image.tif` |
| `output/` | Gambar hasil, label segmentasi, dan pengukuran |

## Langkah-Langkah Pipeline

| Langkah | Skrip | Pemrosesan | Output di `output/` |
| --- | --- | --- | --- |
| 1. Eksplorasi | `01_explore.py` | Membaca TIFF, mencetak bentuk dan tipe datanya, serta merender gambar asli. | `01_original.png` |
| 2. Threshold | `02_threshold.py` | Menormalisasi intensitas grayscale ke 8 bit, menerapkan Gaussian blur 5 × 5 dan thresholding Otsu, menghapus objek yang lebih kecil dari 50 piksel, dan menerapkan binary opening. | `02_threshold.png` |
| 3. Watershed | `03_watershed.py` | Menghitung distance transform latar depan dan menggunakan local maxima yang berjarak minimal 15 piksel dalam setiap komponen terhubung sebagai penanda watershed. | `03_watershed.png`, `labels.npy` |
| 4. Penghitungan | `04_count_and_overlay.py` | Menghitung region dengan luas 50 hingga 1.500 piksel inklusif dan menelusuri konturnya dengan warna hijau pada gambar asli. | `04_final_count.png` |
| 5. Ekspor | `05_export_data.py` | Menerapkan filter luas yang sama dan mengekspor ID label, luas, keliling, dan centroid dari setiap region yang dipertahankan. | `cell_metrics.csv` |

## Cara Menjalankan

Gunakan Python 3.11 dan jalankan perintah berikut dari root proyek. Buat dan aktifkan virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Letakkan TIFF BBBC039 di `data/sample_image.tif`. Untuk mereproduksi contoh ini, gunakan `IXMtest_A02_s1_w1051DAA7C-7042-435F-99F0-1E847D9B42CB.tif` dari arsip gambar dataset. Kemudian jalankan skrip secara berurutan.

```powershell
python scripts/01_explore.py
python scripts/02_threshold.py
python scripts/03_watershed.py
python scripts/04_count_and_overlay.py
python scripts/05_export_data.py
```

### Aplikasi Streamlit

Setelah menginstal dependensi, jalankan aplikasi lokal dari root proyek.

```powershell
python -m streamlit run app.py
```

Unggah TIFF, PNG, atau JPEG untuk melihat jumlah inti sel dan overlay konturnya, serta unduh pengukurannya sebagai CSV.

## Hasil

Gambar contoh menghasilkan **91 inti sel yang dipertahankan** setelah penyaringan luas. [Overlay akhir](output/04_final_count.png) menunjukkan kontur hijaunya. [Mask yang dibersihkan](output/02_threshold.png) dan [visualisasi watershed](output/03_watershed.png) menunjukkan hasil segmentasi antara.

[CSV metrik](output/cell_metrics.csv) berisi satu baris per inti sel yang dipertahankan dengan kolom `Cell_ID`, `Area_Pixels`, `Perimeter`, `Centroid_Y`, dan `Centroid_X`. Luas dalam piksel persegi, keliling dalam piksel, dan centroid menggunakan koordinat baris (Y) dan kolom (X) berbasis nol.
