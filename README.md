# Arsip Hijau

## Menjalankan aplikasi

1. Pastikan Python 3 terpasang.
2. Jalankan `Jalankan Arsip Hijau.bat`.
3. Buka `http://127.0.0.1:4173` di browser.
4. Hentikan server dengan `Ctrl+C` pada jendela server.

Riwayat tanda terima disimpan di database SQLite pada folder data pengguna (`%LOCALAPPDATA%\ArsipHijau\riwayat.sqlite3` di Windows). Jika sebelumnya ada riwayat pada browser ini, aplikasi akan memindahkannya ke SQLite saat pertama kali database kosong.

## Mengakses dari perangkat lain di jaringan lokal

Jalankan `python server.py --host 0.0.0.0`, lalu akses alamat IP komputer server, misalnya `http://192.168.1.20:4173`. Komputer server harus tetap menyala dan firewall mungkin perlu mengizinkan koneksi pada port 4173.

Server ini belum memakai login atau HTTPS. Gunakan hanya pada jaringan pribadi yang dipercaya; jangan buka aksesnya ke internet. Database berada di komputer yang menjalankan server. Master Excel masih tersimpan di browser masing-masing, sehingga perlu diimpor pada setiap perangkat.
