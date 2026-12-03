import csv
from django.contrib.auth import authenticate
from django.db.models import Count
from django.http import HttpResponse
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .ingest import PaketTidakValid, hash_key, simpan_paket
from .models import Deteksi, Perangkat, Pembacaan, RiwayatPenanganan, STATUS, Titik


def peran(u):
    return "admin" if u.is_superuser else (u.groups.values_list("name", flat=True).first() or "petugas")


def izinkan(request, *roles):
    if peran(request.user) not in roles:
        raise PermissionDenied("Peran tidak berwenang")


def titik_dict(t):
    return {"id": t.id, "lat": t.lat, "lon": t.lon, "jenis": t.jenis, "keparahan": t.keparahan,
            "jumlah_deteksi": t.jumlah_deteksi, "puncak_az_g": round(t.puncak_az_g, 2),
            "status": t.status, "diperbarui": t.diperbarui.isoformat()}


# ---------- UC-01 Login ----------
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def login(request):
    u = authenticate(username=request.data.get("email", ""), password=request.data.get("password", ""))
    if not u:  # pesan generik, tidak membocorkan bagian yang salah
        return Response({"detail": "Email atau kata sandi salah"}, status=401)
    token, _ = Token.objects.get_or_create(user=u)
    return Response({"token": token.key, "peran": peran(u), "nama": u.get_full_name() or u.username})


# ---------- UC-02 Ingest cadangan (sinkronisasi ulang MicroSD) ----------
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def ingest(request):
    """Header: X-API-Key. Body: satu paket JSON atau list paket (batch dari SD)."""
    paket = request.data if isinstance(request.data, list) else [request.data]
    key, diterima, ditolak = request.headers.get("X-API-Key", ""), 0, []
    for i, p in enumerate(paket):
        kode = p.get("device", "") if isinstance(p, dict) else ""
        perangkat = Perangkat.objects.filter(kode=kode, api_key_hash=hash_key(key)).first()
        if not perangkat:
            return Response({"detail": "Perangkat atau kunci API tidak valid"}, status=401)
        try:
            simpan_paket(perangkat, p, sumber="sd_sync")
            diterima += 1
        except PaketTidakValid as e:
            ditolak.append({"index": i, "alasan": str(e)})
    return Response({"diterima": diterima, "ditolak": ditolak}, status=201 if diterima else 400)


# ---------- UC-04 Peta ----------
@api_view(["GET"])
def titik_list(request):
    from django.conf import settings
    qs = Titik.objects.filter(jumlah_deteksi__gte=settings.MIN_DETEKSI).order_by("-diperbarui")
    for f in ("keparahan", "status", "jenis"):
        if request.GET.get(f):
            qs = qs.filter(**{f: request.GET[f]})
    if request.GET.get("dari"):
        qs = qs.filter(diperbarui__date__gte=request.GET["dari"])
    if request.GET.get("sampai"):
        qs = qs.filter(diperbarui__date__lte=request.GET["sampai"])
    return Response([titik_dict(t) for t in qs[:2000]])


# ---------- UC-06 Status penanganan ----------
@api_view(["PATCH"])
def titik_status(request, pk):
    izinkan(request, "petugas", "pengelola", "admin")
    status = request.data.get("status")
    if status not in dict(STATUS):
        return Response({"detail": "Status tidak valid"}, status=400)
    try:
        t = Titik.objects.get(pk=pk)
    except Titik.DoesNotExist:
        return Response({"detail": "Titik tidak ditemukan"}, status=404)
    t.status = status
    t.save()
    RiwayatPenanganan.objects.create(titik=t, pengguna=request.user, status_baru=status,
                                     catatan=str(request.data.get("catatan", ""))[:200])
    return Response(titik_dict(t))


@api_view(["GET"])
def sinyal(request, pk):
    izinkan(request, "pengelola", "admin")
    qs = Pembacaan.objects.filter(sesi_id=pk).order_by("-waktu_mulai")[:50]
    return Response([{"t": p.waktu_mulai.isoformat(), "fs": p.fs_hz, "acc": p.acc, "gyr": p.gyr} for p in qs])


@api_view(["GET"])
def ringkasan(request):
    from django.conf import settings
    titik = Titik.objects.filter(jumlah_deteksi__gte=settings.MIN_DETEKSI)
    dist = dict(Deteksi.objects.values_list("kelas").annotate(n=Count("id")))
    return Response({
        "total_deteksi": Deteksi.objects.count(),
        "total_titik": titik.count(),
        "lubang_parah": titik.filter(keparahan="parah").count(),
        "distribusi": {k: dist.get(k, 0) for k in ("mulus", "polisi_tidur", "lubang", "bergelombang")},
        "node": [{"kode": p.kode, "online": p.online, "terakhir_terlihat": p.terakhir_terlihat,
                  "baterai": p.baterai, "lat": p.last_lat, "lon": p.last_lon} for p in Perangkat.objects.all()],
    })


@api_view(["GET"])
def rekap_export(request):
    izinkan(request, "pengelola", "admin")
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="rekap_titik.csv"'
    w = csv.writer(resp)
    w.writerow(["id", "lat", "lon", "jenis", "keparahan", "jumlah_deteksi", "puncak_az_g", "status", "diperbarui"])
    for t in Titik.objects.all():
        w.writerow([t.id, t.lat, t.lon, t.jenis, t.keparahan, t.jumlah_deteksi, round(t.puncak_az_g, 2), t.status, t.diperbarui])
    return resp
