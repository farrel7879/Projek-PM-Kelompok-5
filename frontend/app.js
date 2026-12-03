const API = "/api/v1", $ = s => document.querySelector(s);
const WARNA = { lubang: "#d32f2f", polisi_tidur: "#f9a825", bergelombang: "#1976d2", mulus: "#2e7d32" };
const NAMA = { lubang: "Lubang", polisi_tidur: "Polisi tidur", bergelombang: "Bergelombang", mulus: "Mulus" };
const RADIUS = { ringan: 7, sedang: 10, parah: 14 };
let token = localStorage.getItem("token"), peran = localStorage.getItem("peran");
let map, layer, chart, timer, promptInstall;

const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opt = {}) {
  const r = await fetch(API + path, { ...opt, headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Token " + token } : {}), ...opt.headers } });
  if (r.status === 401 && token) { keluar(); throw new Error("Sesi berakhir"); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
  return r;
}

// ---- Login / logout ----
$("#form-login").onsubmit = async e => {
  e.preventDefault(); $("#login-err").textContent = "";
  try {
    const d = await (await api("/auth/login/", { method: "POST", body: JSON.stringify({ email: $("#email").value, password: $("#password").value }) })).json();
    token = d.token; peran = d.peran; localStorage.setItem("token", token); localStorage.setItem("peran", peran); localStorage.setItem("nama", d.nama);
    mulai();
  } catch (err) { $("#login-err").textContent = err.message; }
};
function keluar() {
  localStorage.clear(); token = null; clearInterval(timer);
  if (window.caches) caches.keys().then(k => k.forEach(x => caches.delete(x)));  // bersihkan data cache pengguna
  $("#app").hidden = true; $("#login").hidden = false;
}
$("#logout").onclick = keluar;

// ---- Dashboard ----
function mulai() {
  $("#login").hidden = true; $("#app").hidden = false;
  $("#user").textContent = `${localStorage.getItem("nama")} (${peran})`;
  $("#export").hidden = !["pengelola", "admin"].includes(peran);
  if (!map) {
    map = L.map("map").setView([-5.4204, 105.2611], 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap" }).addTo(map);
    layer = L.layerGroup().addTo(map);
    chart = new Chart($("#chart"), { type: "bar", data: { labels: Object.values(NAMA), datasets: [{ label: "Jumlah deteksi", data: [], backgroundColor: Object.keys(NAMA).map(k => WARNA[k]) }] }, options: { plugins: { legend: { display: false } } } });
  }
  refresh(); clearInterval(timer); timer = setInterval(refresh, 10000);   // pembaruan hampir real-time
}

async function refresh() {
  try {
    const q = new URLSearchParams();
    for (const f of ["keparahan", "status", "jenis"]) if ($("#f-" + f).value) q.set(f, $("#f-" + f).value);
    const [titik, rk] = await Promise.all([api("/titik/?" + q).then(r => r.json()), api("/ringkasan/").then(r => r.json())]);
    $("#net").hidden = true;
    layer.clearLayers();
    titik.forEach(t => {
      const opsi = [["belum", "Belum ditangani"], ["proses", "Dalam proses"], ["selesai", "Selesai"]]
        .map(([v, n]) => `<option value="${v}" ${t.status === v ? "selected" : ""}>${n}</option>`).join("");
      L.circleMarker([t.lat, t.lon], { radius: RADIUS[t.keparahan] || 8, color: WARNA[t.jenis], fillColor: WARNA[t.jenis], fillOpacity: .7 })
        .bindPopup(`<b>${esc(NAMA[t.jenis])}</b> – ${esc(t.keparahan)}<br>Puncak az: ${t.puncak_az_g} g<br>Deteksi: ${t.jumlah_deteksi}<br>
          ${t.lat.toFixed(5)}, ${t.lon.toFixed(5)}<br>Diperbarui: ${new Date(t.diperbarui).toLocaleString("id-ID")}<br>
          <select onchange="ubahStatus(${t.id}, this.value)">${opsi}</select>`).addTo(layer);
    });
    $("#c-titik").textContent = rk.total_titik; $("#c-parah").textContent = rk.lubang_parah; $("#c-deteksi").textContent = rk.total_deteksi;
    const waktu = rk.node.map(n => n.terakhir_terlihat).filter(Boolean).sort().pop();
    $("#c-node").textContent = waktu ? new Date(waktu).toLocaleTimeString("id-ID") : "-";
    chart.data.datasets[0].data = Object.keys(NAMA).map(k => rk.distribusi[k] || 0); chart.update();
    $("#nodes").innerHTML = "<b>Perangkat</b>" + rk.node.map(n => `<div class="n"><span>${esc(n.kode)}</span><span>${n.online ? "🟢 online" : "⚪ offline"}${n.baterai != null ? " · " + n.baterai + "%" : ""}</span></div>`).join("");
  } catch (e) { $("#net").hidden = false; }
}
window.ubahStatus = async (id, status) => {
  try { await api(`/titik/${id}/status/`, { method: "PATCH", body: JSON.stringify({ status }) }); refresh(); }
  catch (e) { alert("Gagal memperbarui: " + e.message); }
};
["keparahan", "status", "jenis"].forEach(f => $("#f-" + f).onchange = refresh);
$("#export").onclick = async () => {
  const b = await (await api("/rekap/export/")).blob();
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(b), download: "rekap_titik.csv" }); a.click();
};

// ---- PWA ----
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); promptInstall = e; $("#install").hidden = false; });
$("#install").onclick = async () => { promptInstall.prompt(); await promptInstall.userChoice; $("#install").hidden = true; };
window.addEventListener("offline", () => $("#net").hidden = false);
window.addEventListener("online", refresh);

token ? mulai() : ($("#login").hidden = false);
