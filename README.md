# Panduan Instalasi — Rumah Literasi Mraen Mimpi

Sistem manajemen donasi dan literasi berbasis web, terdiri dari dua bagian:
- **Backend** — REST API (Node.js/Express + Sequelize ORM), di root repository
- **Frontend** — Single Page App (React + Vite), di folder `frontend/`

---

## 1. Prasyarat

Pastikan sudah terinstal di komputer Anda:

| Tools | Versi Minimal | Cek dengan |
|---|---|---|
| Node.js | 18.x (disarankan 20.x/22.x LTS) | `node -v` |
| npm | bawaan Node.js | `npm -v` |
| Git | terbaru | `git -v` |

Untuk **development lokal**, database menggunakan **SQLite** secara default — tidak perlu install database server terpisah. Database server (MySQL) hanya dibutuhkan untuk deployment production (lihat [Bagian 6](#6-setup-production)).

---

## 2. Clone Repository

```bash
git clone https://github.com/060giovanni/rumah-literasi.git
cd rumah-literasi
```

---

## 3. Setup Backend

### 3.1 Install dependencies

Dijalankan dari root folder repository:

```bash
npm install
```

### 3.2 Buat file environment (`.env`)

Buat file `.env` di root folder (sejajar dengan `package.json` backend), isi sesuai tabel berikut. Untuk development lokal, bagian **Database** boleh dikosongkan karena sistem otomatis memakai SQLite.

```env
# ── Aplikasi ──────────────────────────────
NODE_ENV=development
APP_PORT=3001
APP_URL=http://localhost:3001
APP_ORIGIN=http://localhost:5173
APP_SECRET=ganti-dengan-string-acak-yang-panjang

# ── Database (hanya dipakai saat NODE_ENV=production) ──
DB_HOST=
DB_PORT=
DB_DATABASE=
DB_USERNAME=
DB_PASSWORD=

# ── Email (SMTP, untuk verifikasi akun & OTP) ──
MAIL_HOST=
MAIL_PORT=587
MAIL_USER=
MAIL_PASS=
NODEMAILER_FROM=
ACTIVATE_EMAIL=true

# ── Pembayaran (Midtrans) ─────────────────
ACTIVATE_PAYMENT=true
MIDTRANS_MERCHANT_ID=
MIDTRANS_CLIENT_KEY=
MIDTRANS_SERVER_KEY=
MIDTRANS_API_URL=
MIDTRANS_CALLBACK_URL=

# ── Pengiriman (Biteship) ──────────────────
SHIPMENT_MODE=live
BITESHIP_API_URL=https://api.biteship.com
BITESHIP_API_KEY=
BITESHIP_API_COURIER=

# ── Data Merchant (pengirim donasi buku) ───
MERCHANT_NAME=
MERCHANT_PHONE=
MERCHANT_EMAIL=
MERCHANT_ADDRESS=
MERCHANT_ZIPCODE=
MERCHANT_AREA_ID=
MERCHANT_LATITUDE=
MERCHANT_LONGITUDE=
```

> **Catatan keamanan:** jangan pernah commit file `.env` ke Git (sudah masuk `.gitignore`), dan jangan bagikan isinya lewat dokumen/chat yang tidak aman. `APP_SECRET` sebaiknya string acak minimal 32 karakter (bisa generate dengan `openssl rand -hex 32`).

Penjelasan nilai penting:
- `APP_ORIGIN` — harus sama persis dengan URL tempat frontend berjalan (dipakai untuk validasi CORS)
- `MIDTRANS_*` — didapat dari dashboard [Midtrans](https://dashboard.midtrans.com) (gunakan kredensial **Sandbox** untuk development, **Production** untuk live)
- `BITESHIP_API_KEY` — didapat dari dashboard akun [Biteship](https://biteship.com)
- `MERCHANT_*` — data pengirim yang dipakai sistem saat membuat pesanan pengiriman ke Biteship

### 3.3 Setup database (migration & seed)

```bash
npm run db:migrate    # membuat seluruh tabel
npm run db:seed       # mengisi data awal (provinsi/kota/kecamatan, akun contoh, dll.)
```

Kalau perlu mengulang dari nol (khusus development, database SQLite akan dihapus dan dibuat ulang):

```bash
npm run db:refresh
```

### 3.4 Jalankan backend

```bash
npm run dev      # mode development (auto-restart saat ada perubahan kode)
# atau
npm start        # mode biasa
```

Backend berjalan di `http://localhost:3001` (atau sesuai `APP_PORT`). Cek dengan membuka `http://localhost:3001/api/_healthcheck` di browser — harus merespons OK.

---

## 4. Setup Frontend

Buka terminal baru (biarkan backend tetap berjalan).

### 4.1 Masuk ke folder frontend & install dependencies

```bash
cd frontend
npm install
```

### 4.2 Buat file environment (`.env`)

Buat file `.env` di dalam folder `frontend/`:

```env
VITE_BASE_URL=http://localhost:3001
VITE_NOMINATIM_EMAIL=email-anda@example.com
```

- `VITE_BASE_URL` — alamat backend (harus sama dengan `APP_PORT` backend di atas)
- `VITE_NOMINATIM_EMAIL` — email yang dikirim sebagai header saat memanggil OpenStreetMap Nominatim (pencarian lokasi di peta); isi email aktif sesuai [kebijakan penggunaan Nominatim](https://operations.osmfoundation.org/policies/nominatim/)

### 4.3 Jalankan frontend

```bash
npm run dev
```

Frontend berjalan di `http://localhost:5173` (port default Vite). Buka alamat ini di browser untuk mengakses aplikasi.

---

## 5. Login Pertama Kali (Development)

Data seeder membuat beberapa akun contoh untuk keperluan development:

| Role | Email | Password |
|---|---|---|
| Superadmin | `superadmin@example.com` | `password` |
| Admin | `admin@example.com` | `password` |

> ⚠️ **Akun ini hanya untuk kebutuhan development lokal.** Jangan pernah menjalankan seeder ini di environment production, atau pastikan akun contoh ini dihapus/diganti passwordnya sebelum sistem dipakai publik.

---

## 6. Setup Production

Perbedaan utama dari setup development:

1. **Set `NODE_ENV=production`** di `.env` — sistem otomatis beralih memakai konfigurasi database MySQL (bukan SQLite lagi).
2. **Siapkan database MySQL** dan isi `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD` di `.env`.
3. Jalankan migration & seed seperlunya saja (biasanya **tanpa** seeder akun contoh):
   ```bash
   npm run db:migrate
   ```
4. **Build frontend** menjadi berkas statis:
   ```bash
   cd frontend && npm run build
   ```
   Hasil build ada di `frontend/dist/`, siap di-deploy ke layanan hosting statis (Vercel, Netlify, dsb.) atau disajikan lewat web server (Nginx).
5. **Jalankan backend dengan PM2** (sudah ada `ecosystem.config.js` di root):
   ```bash
   npm install -g pm2
   pm2 start ecosystem.config.js
   pm2 save
   ```
6. Gunakan kredensial **live/production** untuk `MIDTRANS_*` dan `BITESHIP_API_KEY` (bukan sandbox), dan pastikan `APP_ORIGIN` diisi domain frontend production yang sebenarnya.

> Repository ini juga menyertakan `vercel.json` di root dan di `frontend/`, yang berarti backend dan frontend juga bisa dideploy terpisah ke [Vercel](https://vercel.com) apabila lebih sesuai dengan infrastruktur yang dipakai.

---

## 7. Troubleshooting

| Masalah | Kemungkinan Penyebab |
|---|---|
| Frontend tidak bisa memanggil API / error CORS | `APP_ORIGIN` di backend `.env` tidak sama persis dengan URL frontend yang sedang berjalan |
| Login gagal terus / OTP tidak masuk email | Konfigurasi `MAIL_*` belum benar, atau `ACTIVATE_EMAIL` bernilai `false` |
| Gagal membuat donasi finansial (redirect pembayaran gagal) | Kredensial `MIDTRANS_*` belum diisi/salah, atau `ACTIVATE_PAYMENT` bernilai `false` |
| Ongkos kirim/kurir tidak muncul saat donasi buku | `BITESHIP_API_KEY` belum diisi/tidak valid, atau data `MERCHANT_*` (lokasi pengirim) belum lengkap |
| `npm run db:migrate` error | Pastikan sudah `npm install` di root, dan folder `database/` bisa ditulis (development/SQLite) |
| Port sudah dipakai (`EADDRINUSE`) | Ubah `APP_PORT` (backend) di `.env`, atau jalankan `npm run dev -- --port <port-lain>` (frontend) |

---

## 8. Pengujian (Opsional)

Repository ini juga menyertakan skrip pengujian performa dan keamanan dasar (Python) — lihat `README.md` di root untuk detail cara menjalankan `performance_test.py` dan `security_test.py`.

---

## 9. Ringkasan Perintah Cepat

```bash
# Backend (dari root folder)
npm install
npm run db:migrate
npm run db:seed
npm run dev

# Frontend (folder terpisah, terminal baru)
cd frontend
npm install
npm run dev
```

Setelah keduanya berjalan, buka `http://localhost:5173` di browser.
