# Encrypt / Decrypt GUI

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![GUI](https://img.shields.io/badge/GUI-Tkinter-informational)
![Encryption](https://img.shields.io/badge/AES--256--GCM-PBKDF2-orange)
![License](https://img.shields.io/badge/License-MIT-green)

Aplikasi desktop sederhana untuk mengenkripsi dan mendekripsi file atau folder dengan password, memakai AES-256-GCM. Dibuat dengan Python (Tkinter) dan pustaka [cryptography](https://cryptography.io/).


## Daftar Isi

- [Tampilan](#tampilan)
- [Fitur](#fitur)
- [Persyaratan](#persyaratan)
- [Instalasi](#instalasi)
- [Cara Pakai](#cara-pakai)
- [Format File dan Keamanan](#format-file-dan-keamanan)
- [Pemecahan Masalah](#pemecahan-masalah)
- [Struktur Proyek](#struktur-proyek)
- [Kontribusi](#kontribusi)
- [Penafian](#penafian)
- [Lisensi](#lisensi)

## Tampilan

![Tampilan Encrypt / Decrypt GUI](docs/screenshot.png)

*Tangkapan layar di Linux dengan data contoh. Gaya jendela mengikuti sistem operasi.*

## Fitur

- **Pilih target:** satu file, banyak file sekaligus, atau seluruh folder beserta sub-foldernya.
- **Lokasi hasil:** di tempat file asli berada, atau di folder lain. Pada folder lain, struktur folder asli dipertahankan, dan nama yang sama diberi nomor (`a (2).txt.enc`) agar tidak saling timpa.
- **Ceklis hapus file asli** setelah dienkripsi (bawaannya mati, dengan konfirmasi sebelum mulai). File hanya dihapus setelah berhasil diproses.
- **Mode dekripsi** dengan ceklis hapus file `.enc`.
- **Opsi jika hasil sudah ada:** timpa atau lewati.
- **Password dengan konfirmasi** dan opsi menampilkan password.
- **File besar aman:** diproses bertahap, tidak dimuat utuh ke memori.
- **Progress bar, log, dan tombol Stop.** Proses yang dihentikan tidak meninggalkan file setengah jadi.
- **Pengecekan integritas:** file yang rusak atau password yang salah ditolak, dan tidak menghasilkan file keluaran.

Yang dilewati otomatis: file `.enc` saat enkripsi, file selain `.enc` saat dekripsi, tautan simbolik, dan file skrip `encrypt-recursive.js`, `decrypt-recursive.js`, `EncryptAll.bat`, `DecryptAll.bat`, serta `encrypt_gui.py` itu sendiri.

## Persyaratan

| Komponen | Keterangan |
|---|---|
| [Python](https://www.python.org/) 3.9 atau lebih baru | Beserta Tkinter |
| [cryptography](https://pypi.org/project/cryptography/) | Dipasang lewat `pip` |

Berjalan offline setelah terpasang.

## Instalasi

Unduh kode program (ganti `USERNAME` dengan akun GitHub pemilik repositori):

```bash
git clone https://github.com/denta-ah/encryptor.git
cd encryptor
```

Bisa juga lewat **Code > Download ZIP**.

### Cek apakah `cryptography` sudah terpasang

```bash
py -c "import cryptography; print(cryptography.__version__)"
```

Jika muncul nomor versi, sudah terpasang. Jika muncul `ModuleNotFoundError`, pasang dengan langkah di bawah.

### Windows

**Cara termudah: klik dua kali `JalankanEncryptGUI.bat`.** Tanpa mengetik di terminal.

1. Pasang Python dari [python.org](https://www.python.org/downloads/) (centang **Add python.exe to PATH**), atau jalankan `winget install Python.Python.3.13` di PowerShell.
2. Klik dua kali `run_EncryptGUI.bat`.
3. Jika `cryptography` belum terpasang, skrip menawarkan memasangnya otomatis (perlu internet, cukup sekali). Tekan Enter untuk setuju.
4. Jendela aplikasi terbuka tanpa jendela hitam tersisa.

Buat pintasan agar lebih praktis: klik kanan `run_EncryptGUI.bat` > **Kirim ke** > **Desktop (buat pintasan)**.

Cara manual lewat terminal:

```powershell
py -m pip install -U -r requirements.txt
py encrypt_gui.py
```

### Linux (Ubuntu/Debian)

```bash
sudo apt install python3 python3-tk python3-venv
python3 -m venv .venv
source .venv/bin/activate
pip install -U -r requirements.txt
python3 encrypt_gui.py
```

### macOS

Memerlukan [Homebrew](https://brew.sh/).

```bash
brew install python python-tk
python3 -m venv .venv
source .venv/bin/activate
pip install -U -r requirements.txt
python3 encrypt_gui.py
```

> Di Linux dan macOS, jalankan `source .venv/bin/activate` setiap membuka terminal baru.

## Cara Pakai

### Enkripsi

1. Pilih mode **Enkripsi**.
2. Klik **Tambah File...** (bisa memilih banyak file) dan/atau **Tambah Folder...**.
3. Pilih lokasi hasil: **Di tempat file asli berada** atau **Folder lain**.
4. Centang **Hapus file asli setelah dienkripsi** jika diperlukan.
5. Isi password dan ulangi password.
6. Klik **Mulai Enkripsi**.

Hasilnya `namafile.ext.enc`. Contoh: `laporan.docx` menjadi `laporan.docx.enc`.

### Dekripsi

1. Pilih mode **Dekripsi**.
2. Tambahkan file `.enc` atau folder yang berisi file `.enc`.
3. Pilih lokasi hasil dan, jika perlu, centang **Hapus file .enc setelah didekripsi**.
4. Isi password yang sama saat enkripsi, lalu klik **Mulai Dekripsi**.

> **Peringatan:** jika password hilang, data tidak dapat dipulihkan. Simpan password di tempat aman, terutama bila ceklis hapus file asli dipakai. Untuk data penting, coba dulu pada beberapa file dan pastikan dekripsi berhasil sebelum menghapus yang asli.

## Format File dan Keamanan

```text
"ENC1" (4 byte) | salt (16) | iv (12) | tag (16) | ciphertext
```

| Aspek | Nilai |
|---|---|
| Algoritma | AES-256-GCM (enkripsi terautentikasi) |
| Turunan kunci | PBKDF2-HMAC-SHA256, 200.000 iterasi, kunci 32 byte |
| Salt dan IV | Acak, baru untuk setiap file |
| Password | Dikodekan UTF-8 |

Catatan:
- Nama file dan ukurannya tidak disembunyikan; hanya isi file yang dienkripsi.
- Kekuatan perlindungan bergantung pada password. Pakai password panjang dan unik.
- Menghapus file asli bersifat biasa (bukan penghapusan aman), sehingga datanya mungkin masih bisa dipulihkan dengan perangkat khusus.
- Proyek ini belum diaudit secara independen. Untuk kebutuhan sangat sensitif, pertimbangkan perangkat lunak yang sudah teruji luas.

## Pemecahan Masalah

| Masalah | Solusi |
|---|---|
| `Pustaka 'cryptography' belum terpasang` | `py -m pip install cryptography` dengan Python yang sama dengan yang menjalankan aplikasi |
| `Password salah atau file rusak` | Periksa password (huruf besar/kecil dan spasi). Jika benar, file kemungkinan rusak atau terpotong |
| `Bukan file terenkripsi yang valid` | File bukan hasil program ini atau skrip Node `ENC1` yang kompatibel |
| `py` tidak dikenali | Coba `python` atau `python3` |
| `JalankanEncryptGUI.bat` bilang Python belum ditemukan | Pasang Python dan centang **Add python.exe to PATH**, lalu klik dua kali lagi. Pastikan komponen **tcl/tk** ikut terpasang |
| Windows menampilkan peringatan SmartScreen saat membuka `.bat` | Wajar untuk file hasil unduhan. Buka isinya dengan Notepad untuk memeriksa, lalu pilih **More info > Run anyway** jika Anda percaya |
| `externally-managed-environment` (Linux/macOS) | Pakai virtual environment seperti pada langkah instalasi |

## Struktur Proyek

```text
encrypt-gui/
├── docs/
│   └── screenshot.png
├── run_EncryptGUI.bat
├── LICENSE
├── README.md
├── requirements.txt
└── encrypt_gui.py
```

## Penafian

Perangkat lunak ini disediakan apa adanya, tanpa jaminan. Pembuat tidak bertanggung jawab atas kehilangan data, termasuk akibat lupa password atau penghapusan file asli. Selalu simpan cadangan data penting.

## Lisensi

Dirilis di bawah [Lisensi MIT](LICENSE). Pustaka `cryptography` tidak disertakan dan memiliki lisensinya sendiri.

## Ucapan Terima Kasih

- [cryptography](https://cryptography.io/) untuk implementasi AES-GCM
