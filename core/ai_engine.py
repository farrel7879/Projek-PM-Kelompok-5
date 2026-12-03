"""
TITIK SAMBUNG AI  --  tim AI cukup mengganti isi fungsi classify().

INPUT : objek Pembacaan  -> .acc [[ax,ay,az]...], .gyr [[gx,gy,gz]...],
                            .fs_hz, .kecepatan_kmh, .lat, .lon
OUTPUT: dict {"kelas": "mulus|polisi_tidur|lubang|bergelombang",
              "keyakinan": 0..1, "puncak_az_g": float, "model_versi": str}
        atau None bila jendela tidak valid (mis. kecepatan < 5 km/jam).

Contoh nanti:  model = joblib.load("rf_v1.joblib"); fitur = ekstrak(pembacaan); ...
Versi di bawah hanya PLACEHOLDER aturan sederhana agar alur end-to-end bisa dites.
"""
from django.conf import settings

MODEL_VERSI = "placeholder-aturan-v0"


def keparahan(puncak_g: float) -> str:
    ringan, sedang = settings.AMBANG_KEPARAHAN_G
    return "ringan" if puncak_g < ringan else "sedang" if puncak_g <= sedang else "parah"


def classify(pb):
    az = [s[2] for s in pb.acc]
    if len(az) < 10 or (pb.kecepatan_kmh is not None and pb.kecepatan_kmh < settings.MIN_KECEPATAN_KMH):
        return None
    rata = sum(az) / len(az)
    dev = [a - rata for a in az]
    puncak = max(abs(d) for d in dev)
    if puncak < 0.5:
        return {"kelas": "mulus", "keyakinan": 0.9, "puncak_az_g": puncak, "model_versi": MODEL_VERSI}
    kuat = [d for d in dev if abs(d) > 0.2]; lintas_nol = sum(1 for i in range(1, len(kuat)) if kuat[i - 1] * kuat[i] < 0)
    kelas = "bergelombang" if lintas_nol > 12 else "lubang"
    return {"kelas": kelas, "keyakinan": 0.6, "puncak_az_g": puncak, "model_versi": MODEL_VERSI}

