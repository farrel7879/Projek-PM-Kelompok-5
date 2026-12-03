# RoadMon – Starter Website (Backend + Frontend PWA)

Sesuai proposal: ESP32 → MQTT (Mosquitto) → Django REST + DB → Dashboard GIS (Leaflet) yang bisa dipasang sebagai PWA.
Bagian AI **belum ada**: ada satu titik sambung di `core/ai_engine.py` (sementara aturan sederhana/placeholder).

## Struktur
```
config/            pengaturan Django + urls (juga melayani frontend di "/")
core/models.py     tabel: Perangkat, Sesi, Pembacaan, Deteksi, Titik, Riwayat, Notifikasi
core/ingest.py     SATU jalur simpan data (dipakai MQTT & /ingest/) + klaster 10 m + notifikasi
core/ai_engine.py  <-- tempat tim AI memasang model
core/views.py      REST API (Tabel 16 proposal)
core/management/commands/mqtt_worker.py   subscriber MQTT
core/management/commands/bootstrap.py     buat akun demo + NODE-01 + API key
frontend/          PWA: index.html, app.js, style.css, sw.js, manifest.webmanifest, icons/
tools/simulate_node.py   simulator alat (tes tanpa hardware)
```

## Langkah 1 – Jalankan backend (lokal)
```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py bootstrap          # CATAT "API KEY" yang tercetak
python manage.py runserver 0.0.0.0:8000
```
Akun demo (password `ganti-password-123`, WAJIB diganti): `admin@roadmon.local`, `pengelola@roadmon.local`, `petugas@roadmon.local`.

## Langkah 2 – Tes jalur data TANPA alat (HTTP)
```bash
python tools/simulate_node.py --key <API_KEY> --kelas lubang --n 3
python tools/simulate_node.py --key <API_KEY> --kelas bergelombang --lat -5.4210
```
Buka http://localhost:8000 → login → titik muncul di peta (refresh otomatis 10 detik).

## Langkah 3 – Pasang broker MQTT (jalur utama dari ESP32)
```bash
sudo apt install mosquitto mosquitto-clients
sudo mosquitto_passwd -c /etc/mosquitto/passwd roadmon_server
sudo mosquitto_passwd /etc/mosquitto/passwd NODE-01
```
`/etc/mosquitto/conf.d/roadmon.conf`:
```
listener 1883
allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file /etc/mosquitto/acl
```
`/etc/mosquitto/acl`:
```
user roadmon_server
topic readwrite roadmon/#
user NODE-01
topic write roadmon/NODE-01/#
```
Jalankan subscriber (terminal terpisah):
```bash
export MQTT_USER=roadmon_server MQTT_PASS=<password>
python manage.py mqtt_worker
```
Tes: `mosquitto_pub -h localhost -u NODE-01 -P <pw> -t roadmon/NODE-01/telemetry -m '{"gps":{"lat":-5.42,"lon":105.26},"bat":87}'`

## Langkah 4 – Kontrak data untuk tim embedded (ESP32)
| Topik | QoS | Isi |
|---|---|---|
| `roadmon/NODE-01/telemetry` (tiap 5 dtk) | 0 | `{"gps":{"lat":..,"lon":..,"spd_kmh":..},"bat":87}` |
| `roadmon/NODE-01/event` (saat az melewati ambang / tombol) | 1 | paket di bawah |
| `roadmon/NODE-01/status` (last will) | 1 | teks `online` / `offline` |

Paket event (juga format `POST /api/v1/ingest/` dengan header `X-API-Key`, boleh berupa list untuk sinkron MicroSD):
```json
{"device":"NODE-01","t0":"2026-10-05T08:15:30Z","fs":100,"trigger":"az",
 "gps":{"lat":-5.4204,"lon":105.2611,"spd_kmh":28.4},
 "acc":[[0.02,-0.01,1.00], "... 100 sampel, satuan g ..."],
 "gyr":[[0.4,-0.2,0.1], "... 100 sampel, deg/s ..."]}
```
Syarat: `t0` format ISO-8601 UTC, `acc`/`gyr` berisi triplet `[x,y,z]`. Paket yang tidak sesuai ditolak dan dicatat di log.

## Langkah 5 – Sambungkan AI (nanti, oleh tim AI)
Buka `core/ai_engine.py`, ganti isi `classify(pb)`: ambil `pb.acc/gyr/fs_hz/kecepatan_kmh`, ekstrak 104 fitur, `model.predict`, kembalikan
`{"kelas","keyakinan","puncak_az_g","model_versi"}`. Tidak ada bagian lain yang perlu diubah.
Opsi lanjut: pindahkan `classify` ke Celery/cron bila model berat.

## Langkah 6 – PWA di ponsel
PWA **wajib HTTPS** (kecuali `localhost`). Untuk uji di ponsel sebelum punya domain: `ngrok http 8000` atau `cloudflared tunnel`.
Buka di Chrome Android → tombol **"Pasang aplikasi"** / menu ⋮ → *Add to Home screen*. iOS: Safari → Bagikan → *Add to Home Screen*.
Setelah mengubah file frontend, naikkan `V` di `frontend/sw.js` agar cache diperbarui.

## Langkah 7 – Deploy (VPS)
1. `DEBUG=0`, `SECRET_KEY` acak, `ALLOWED_HOSTS=domainanda.com`, database PostgreSQL (`DB_NAME/DB_USER/DB_PASSWORD/DB_HOST`).
2. Jalankan dengan `gunicorn config.wsgi` + `mqtt_worker` sebagai service systemd.
3. Nginx + Let's Encrypt (HTTPS); layani `frontend/` langsung lewat Nginx.
4. Mosquitto dengan TLS (port 8883) untuk ESP32.
5. Telegram: set `TELEGRAM_TOKEN` & `TELEGRAM_CHAT_ID` untuk notifikasi lubang parah.

## Yang masih perlu dikerjakan (sesuai proposal)
- PostGIS & kolom geometri (starter memakai lat/lon biasa; klaster 10 m dihitung di Python).
- `MIN_DETEKSI=3` dan syarat ≥2 sesi (sekarang 1 agar mudah dites).
- Grafik time-series sinyal (endpoint `/sesi/{id}/sinyal/` sudah ada, UI belum), filter tanggal/wilayah di UI.
- Web Push untuk notifikasi di PWA (sekarang notifikasi via Telegram).
- Hash kata sandi bcrypt (bawaan Django: PBKDF2; bisa diganti lewat `PASSWORD_HASHERS`), rate-limit lebih ketat, tes otomatis (STP).
