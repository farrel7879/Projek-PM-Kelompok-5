"""Jalankan SEKALI dari folder proyek (D:\\roadmon\\roadmon):  python patch_server.py"""
import pathlib, sys

def ganti(berkas, lama, baru):
    p = pathlib.Path(berkas)
    teks = p.read_text(encoding="utf-8-sig")
    if baru in teks:
        print(f"[lewati] {berkas}: sudah dipatch"); return
    if teks.count(lama) != 1:
        print(f"[GAGAL] {berkas}: teks asli tidak ditemukan persis 1x"); sys.exit(1)
    p.write_text(teks.replace(lama, baru), encoding="utf-8")
    print(f"[ok] {berkas}")

# 1. pengaturan baru
p = pathlib.Path("config/settings.py")
t = p.read_text(encoding="utf-8-sig")
if "MIN_KECEPATAN_KMH" not in t:
    p.write_text(t.rstrip() + '''

# Gerbang kecepatan & koordinat uji (HANYA untuk tes di dalam ruangan)
MIN_KECEPATAN_KMH = float(os.getenv("MIN_KECEPATAN_KMH", "5"))
TEST_LAT = os.getenv("TEST_LAT", "")
TEST_LON = os.getenv("TEST_LON", "")
''', encoding="utf-8")
    print("[ok] config/settings.py")

# 2. gerbang kecepatan bisa diatur
ganti("core/ai_engine.py", "pb.kecepatan_kmh < 5)", "pb.kecepatan_kmh < settings.MIN_KECEPATAN_KMH)")

# 3. waktu alat belum sinkron (t0 rusak / tahun 1970) -> pakai waktu server
ganti("core/ingest.py",
      '        t0 = parse_datetime(p["t0"])\n        assert t0 is not None\n',
      '        try:\n            t0 = parse_datetime(str(p.get("t0", "")))\n        except ValueError:\n            t0 = None\n'
      '        if t0 is None or t0.year < 2020:\n            t0 = timezone.now()   # jam alat belum sinkron\n')

# 4. GPS belum fix (0,0 / valid=false) -> jangan simpan titik di 0,0
ganti("core/ingest.py", '    gps = p.get("gps") or {}\n',
      '    gps = dict(p.get("gps") or {})\n'
      '    if gps.get("valid") is False or (not gps.get("lat") and not gps.get("lon")):\n'
      '        gps["lat"] = gps["lon"] = None\n'
      '        if settings.TEST_LAT and settings.TEST_LON:   # hanya untuk uji dalam ruangan\n'
      '            gps["lat"], gps["lon"] = float(settings.TEST_LAT), float(settings.TEST_LON)\n')

# 5. telemetri tanpa fix GPS tidak menimpa lokasi terakhir
ganti("core/management/commands/mqtt_worker.py", 'if gps.get("lat") is not None:',
      'if gps.get("valid", True) and gps.get("lat"):')
print("Selesai. Server (runserver) otomatis memuat ulang; jalankan ulang mqtt_worker.")
