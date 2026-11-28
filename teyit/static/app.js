// TEYİT · arayüz · v1 · 2026-11-26 — no inline script (CSP 'self'); every server string is escaped before use.
"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const STATUS = {ilk: "ilk bildirim", guncelleme: "güncelleme", duzeltme: "düzeltme", gecersiz: "geçersiz kılındı"};
const ROUTE = {structured: "Olay tablosundan (SQL)", open: "Bildirim metninden", advice: "Tavsiye isteği",
               out_of_scope: "Kapsam dışı", abstain: "Cevap yok", input: "Girdi"};

function renderAnswer(text) {
  // escape first, then turn [kaynak:N] into buttons and notes into styled lines
  return text.split("\n").map((line) => {
    let h = esc(line).replace(/\[kaynak:(\d+)\]/g, '<button type="button" class="cite" data-id="$1">$1</button>');
    if (line.startsWith("- ")) return `<li>${h.slice(2)}</li>`;
    if (line.startsWith("Not:")) return `<p class="note">${h}</p>`;
    if (line.startsWith("Uyarı:")) return `<p class="warn">${h}</p>`;
    return line.trim() ? `<p>${h}</p>` : "";
  }).join("").replace(/(<li>.*?<\/li>)+/gs, (m) => `<ul class="rows">${m}</ul>`);
}

async function ask(q) {
  $("gonder").disabled = true;
  $("sonuc").hidden = false;
  $("durum").textContent = "Doğrulanıyor…";
  $("durum").className = "badge";
  $("cevap").innerHTML = "";
  $("kaynaklar").innerHTML = "";
  $("kaynak-baslik").hidden = true;
  try {
    const r = await fetch("/sor", {method: "POST", headers: {"Content-Type": "application/json"},
                                   body: JSON.stringify({soru: q})});
    const d = await r.json();
    if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Soru 3–500 karakter olmalı.");
    $("durum").textContent = `${ROUTE[d.yol] || d.yol}${d.cevapsiz ? " · cevap verilmedi" : ""} · ${(d.sure_ms / 1000).toFixed(1)} sn`;
    $("durum").className = "badge " + (d.yol === "advice" ? "advice" : d.cevapsiz ? "abstain" : "ok");
    $("cevap").innerHTML = renderAnswer(d.cevap);
    $("kaynak-baslik").hidden = d.kaynaklar.length === 0;
    $("kaynaklar").innerHTML = d.kaynaklar.map((k) =>
      `<li><button type="button" class="cite" data-id="${k.id}">${k.id}</button> ${esc(k.sirket)} · ${esc(k.konu)} · ${esc(k.tarih)}
       <span class="st ${esc(k.durum)}">${esc(STATUS[k.durum] || k.durum)}</span>${k.uyari ? ' <span class="st warn">talimat benzeri ifade çıkarıldı</span>' : ""}</li>`).join("");
  } catch (e) {
    $("durum").textContent = e.message || "Bir hata oluştu.";
    $("durum").className = "badge abstain";
  } finally {
    $("gonder").disabled = false;
  }
}

async function openSource(id) {
  const r = await fetch(`/kaynak/${encodeURIComponent(id)}`);
  const d = await r.json();
  $("panel").hidden = false;
  if (!r.ok) { $("panel-ust").textContent = d.detail || "Kaynak açılamadı."; $("panel-metin").textContent = ""; return; }
  $("panel-ust").innerHTML = `<strong>[${d.id}] ${esc(d.sirket)}</strong><br>${esc(d.konu)} · ${esc(d.tarih)} · ${esc(STATUS[d.durum] || d.durum)}`;
  $("panel-metin").textContent = d.metin;
  $("panel-not").textContent = d.cikarilan_kaliplar.length ? `Çıkarılan talimat benzeri ifade: ${d.cikarilan_kaliplar.join(", ")}` :
    (d.duzelten ? `Bu bildirim ${d.duzelten} numaralı bildirimle düzeltildi.` : "");
}

document.addEventListener("DOMContentLoaded", () => {
  $("form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("soru").value.trim(); if (q) ask(q); });
  $("soru").addEventListener("input", () => { $("sayac").textContent = `${$("soru").value.length} / 500`; });
  document.querySelectorAll(".ex").forEach((b) => b.addEventListener("click", () => {
    $("soru").value = b.dataset.q; $("sayac").textContent = `${b.dataset.q.length} / 500`; ask(b.dataset.q); }));
  document.addEventListener("click", (e) => { const c = e.target.closest(".cite"); if (c) openSource(c.dataset.id); });
  $("kapat").addEventListener("click", () => { $("panel").hidden = true; });
});
