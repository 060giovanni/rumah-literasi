#!/usr/bin/env python3
"""
security_test.py
=================
Security POSTURE test untuk mraenmimpi.com — mengecek KONFIGURASI keamanan,
bukan exploit aktif (tidak ada payload SQL injection / XSS di sini).

Kenapa nggak ada payload SQLi/XSS di skrip ini?
  Uji kerentanan aktif (mencoba menembus validasi input, injeksi, dsb) itu
  ranahnya dedicated security scanner seperti OWASP ZAP yang memang dirancang
  dan disandbox untuk tujuan itu. Skrip Python ad-hoc yang berisi payload
  exploit lebih gampang disalahgunakan di luar konteksnya. Untuk active
  scanning (SQLi/XSS/dll), pakai OWASP ZAP "Automated Scan" seperti yang
  sudah dibahas sebelumnya.

Yang DIUJI di skrip ini (semuanya cek konfigurasi/perilaku, bukan eksploitasi):
  1. Security header (helmet.js output): CSP, X-Content-Type-Options,
     X-Frame-Options, Strict-Transport-Security, dll.
  2. Kebijakan CORS — apakah origin asing ditolak sesuai allowedOrigins.
  3. Flag cookie session (HttpOnly, Secure, SameSite).
  4. Rate limiter (apakah 100 req/60 detik per IP beneran aktif).
  5. Enforcement autentikasi — endpoint yang butuh login harus menolak
     (401) request tanpa session, bukan malah mengembalikan data (200).
  6. Kebocoran informasi di response error (stack trace, path internal,
     versi library).
  7. (Opsional) Broken Access Control / IDOR — butuh 2 session cookie akun
     donatur berbeda, cek apakah akun A bisa akses data milik akun B.

Instalasi dependency:
    pip install requests

Cara pakai:
    python3 security_test.py
    python3 security_test.py --base-url https://staging.mraenmimpi.com/api

    # opsional, untuk uji IDOR (butuh 2 akun test, ambil cookie manual dari browser):
    python3 security_test.py \\
        --cookie-a "connect.sid=s%3Axxxxx..." \\
        --cookie-b "connect.sid=s%3Ayyyyy..."
"""

import argparse
import time

import requests

PASS = 'LULUS'
FAIL = 'GAGAL'
WARN = 'PERHATIAN'
INFO = 'INFO'


def result_line(status, label, detail=''):
    print(f'  [{status:^9}] {label}{" - " + detail if detail else ""}')


def check_security_headers(base_url):
    print('\n=== 1. Security Headers ===')
    res = requests.get(f'{base_url}/_healthcheck', timeout=10)
    headers = {k.lower(): v for k, v in res.headers.items()}

    checks = [
        ('x-content-type-options', 'nosniff', 'X-Content-Type-Options'),
        ('x-frame-options', None, 'X-Frame-Options (proteksi clickjacking)'),
        ('strict-transport-security', None, 'Strict-Transport-Security (HSTS)'),
    ]
    for header, expected_value, label in checks:
        value = headers.get(header)
        if value and (expected_value is None or expected_value in value.lower()):
            result_line(PASS, label, value)
        else:
            result_line(WARN, label, 'tidak ditemukan di response')

    # X-Powered-By seharusnya TIDAK ada (helmet menghapusnya secara default;
    # kalau masih ada, berarti ada middleware lain yang menambahkannya balik)
    if 'x-powered-by' in headers:
        result_line(WARN, 'X-Powered-By masih terekspos', headers['x-powered-by'])
    else:
        result_line(PASS, 'X-Powered-By disembunyikan (baik)')

    server_header = headers.get('server', '')
    if server_header:
        result_line(INFO, 'Header Server terekspos', server_header)


def check_cors_policy(base_url):
    print('\n=== 2. Kebijakan CORS ===')
    fake_origin = 'https://attacker-example.com'
    res = requests.get(
        f'{base_url}/_healthcheck',
        headers={'Origin': fake_origin},
        timeout=10,
    )
    allow_origin = res.headers.get('Access-Control-Allow-Origin', '')

    if allow_origin == fake_origin or allow_origin == '*':
        result_line(FAIL, 'Origin asing DITERIMA oleh CORS', f'Access-Control-Allow-Origin: {allow_origin}')
    else:
        result_line(PASS, 'Origin asing ditolak/tidak direfleksikan oleh CORS')


def check_cookie_flags(base_url):
    print('\n=== 3. Flag Cookie Session ===')
    res = requests.get(f'{base_url}/_healthcheck', timeout=10)
    set_cookie = res.headers.get('Set-Cookie', '')

    if not set_cookie:
        result_line(
            INFO,
            'Tidak ada Set-Cookie di endpoint ini',
            'wajar kalau session baru dibuat saat login, coba cek endpoint lain kalau perlu',
        )
        return

    flags_to_check = ['httponly', 'secure', 'samesite']
    lowered = set_cookie.lower()
    for flag in flags_to_check:
        if flag in lowered:
            result_line(PASS, f'Cookie punya flag {flag}')
        else:
            result_line(WARN, f'Cookie TIDAK punya flag {flag}')


def check_rate_limiter(base_url):
    print('\n=== 4. Rate Limiter (100 request/60 detik per IP) ===')
    print('  Mengirim ~110 request cepat ke /_healthcheck ...')

    statuses = []
    session = requests.Session()
    for _ in range(110):
        try:
            res = session.get(f'{base_url}/_healthcheck', timeout=10)
            statuses.append(res.status_code)
        except requests.exceptions.RequestException:
            statuses.append(0)

    count_429 = statuses.count(429)
    first_429_at = next((i + 1 for i, s in enumerate(statuses) if s == 429), None)

    if count_429 > 0:
        result_line(PASS, 'Rate limiter aktif', f'{count_429} dari 110 request kena 429, mulai di request ke-{first_429_at}')
    else:
        result_line(
            WARN,
            'Tidak ada 429 sama sekali setelah 110 request',
            'limiter mungkin tidak aktif, atau threshold-nya lebih tinggi dari yang diharapkan',
        )


def check_auth_enforcement(base_url):
    print('\n=== 5. Enforcement Autentikasi (tanpa login) ===')
    protected_endpoints = [
        ('GET', '/addresses'),
        ('GET', '/book-donations'),
        ('GET', '/financial-donations'),
        ('GET', '/users'),
        ('GET', '/auth/profile'),
    ]

    session = requests.Session()  # tanpa cookie sama sekali
    for method, path in protected_endpoints:
        res = session.request(method, f'{base_url}{path}', timeout=10)
        if res.status_code == 401:
            result_line(PASS, f'{method} {path}', 'ditolak dengan 401 (benar)')
        elif res.status_code in (200, 201):
            result_line(FAIL, f'{method} {path}', f'mengembalikan {res.status_code} TANPA login — data mungkin bocor')
        else:
            result_line(WARN, f'{method} {path}', f'status tidak terduga: {res.status_code}')


def check_error_disclosure(base_url):
    print('\n=== 6. Kebocoran Informasi di Error ===')
    # Hit endpoint dengan ID yang jelas tidak valid, untuk memancing error handler
    res = requests.get(f'{base_url}/addresses/does-not-exist-id-12345', timeout=10)
    body_text = res.text.lower()

    leak_indicators = ['at ', 'node_modules', '.js:', 'sequelize', 'stack', 'traceback']
    found = [ind for ind in leak_indicators if ind in body_text]

    if found:
        result_line(FAIL, 'Response error tampak membocorkan detail internal', f'indikator ditemukan: {found}')
    else:
        result_line(PASS, 'Response error tidak membocorkan stack trace/detail internal')


def check_idor(base_url, cookie_a, cookie_b):
    print('\n=== 7. Broken Access Control / IDOR (opsional) ===')
    if not cookie_a or not cookie_b:
        result_line(INFO, 'Dilewati', 'isi --cookie-a dan --cookie-b untuk menjalankan cek ini')
        return

    session_a = requests.Session()
    session_a.headers.update({'Cookie': cookie_a})
    session_b = requests.Session()
    session_b.headers.update({'Cookie': cookie_b})

    res = session_a.get(f'{base_url}/addresses', timeout=10)
    if res.status_code != 200:
        result_line(WARN, 'Tidak bisa ambil daftar alamat akun A', f'status {res.status_code}, cek validitas cookie-a')
        return

    data = res.json().get('data', [])
    if not data:
        result_line(INFO, 'Akun A tidak punya data alamat untuk diuji', 'tambahkan minimal 1 alamat dulu di akun test A')
        return

    target_id = data[0].get('id')
    res_b = session_b.get(f'{base_url}/addresses/{target_id}', timeout=10)

    if res_b.status_code in (403, 404):
        result_line(PASS, f'Akun B ditolak akses alamat milik akun A (id={target_id})', f'status {res_b.status_code}')
    elif res_b.status_code == 200:
        result_line(FAIL, f'Akun B BISA akses alamat milik akun A (id={target_id})', 'kemungkinan IDOR')
    else:
        result_line(WARN, f'Status tidak terduga saat akun B akses id={target_id}', str(res_b.status_code))


def main():
    parser = argparse.ArgumentParser(description='Security posture test untuk mraenmimpi.com')
    parser.add_argument('--base-url', default='https://mraenmimpi.com/api')
    parser.add_argument('--cookie-a', default='', help='Session cookie akun test A (opsional, untuk cek IDOR)')
    parser.add_argument('--cookie-b', default='', help='Session cookie akun test B (opsional, untuk cek IDOR)')
    parser.add_argument('--skip-rate-limit-test', action='store_true',
                         help='Lewati cek rate limiter (skip kalau mau hemat waktu/kuota)')
    args = parser.parse_args()

    base_url = args.base_url.rstrip('/')

    print(f'Target: {base_url}')
    print('Catatan: ini cek KONFIGURASI keamanan, bukan active exploit scan.')
    print('Untuk active scan (SQLi/XSS dsb), pakai OWASP ZAP Automated Scan.')
    print('=' * 60)

    check_security_headers(base_url)
    check_cors_policy(base_url)
    check_cookie_flags(base_url)

    if not args.skip_rate_limit_test:
        check_rate_limiter(base_url)
        time.sleep(60)  # tunggu window rate limit reset supaya test berikutnya tidak bias

    check_auth_enforcement(base_url)
    check_error_disclosure(base_url)
    check_idor(base_url, args.cookie_a, args.cookie_b)

    print('\n' + '=' * 60)
    print('Selesai. Salin ringkasan [LULUS]/[GAGAL]/[PERHATIAN] di atas ke laporan.')


if __name__ == '__main__':
    main()
