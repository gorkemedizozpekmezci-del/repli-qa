// Reflog Nöbetçi arayüzü: bekleme döngüsü → yanıt klibi → tekrar döngü.
// Karar sunucudaki tek router'dan gelir (POST /api/route); burada karar mantığı yoktur.

const MIN_WAIT_MS = Number(new URLSearchParams(location.search).get("wait") ?? 900);
const EXAMPLES = [
  "git reset --hard attım, commitlerim gitti!",
  "merge conflict çıktı ne yapacağım",
  ".env dosyamı GitHub'a push ettim",
  "yanlış dala commit attım",
  "hangi commit bozdu bulamıyorum",
  "bugün hava nasıl?",
];

const $ = (id) => document.getElementById(id);
const stage = $("stage"), loop = $("loop"), answer = $("answer"), statusEl = $("status");
let catalog = { by_id: {} };
let soundOn = false;

async function loadCatalog() {
  const data = await (await fetch("/catalog.json")).json();
  data.by_id = Object.fromEntries(data.clips.map((c) => [c.id, c]));
  catalog = data;
}

function setStatus(text, thinking = false) {
  statusEl.textContent = text;
  statusEl.classList.toggle("thinking", thinking);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function routeQuery(query) {
  try {
    const res = await fetch("/api/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const out = await res.json();
    if (!catalog.by_id[out.clip_id] || out.clip_id === catalog.loop_clip) throw new Error("geçersiz clip_id");
    return out;
  } catch (err) {
    // İstemci tarafı güvenlik ağı: sunucu yoksa da kullanıcı boş ekran görmez.
    return { clip_id: "FALLBACK_01", category: "fallback", confidence: 1, fallback: true,
             layer: "fallback", latency_ms: 0, reason: `Sunucuya ulaşılamadı (${err.message}).` };
  }
}

function showDecision(out, query) {
  const clip = catalog.by_id[out.clip_id];
  $("why").hidden = $("tr-card").hidden = $("json-card").hidden = false;
  $("clip-title").textContent = clip.title;
  const cat = $("clip-cat");
  cat.textContent = out.category;
  cat.classList.toggle("fallback", out.fallback);
  $("clip-layer").textContent = `katman: ${out.layer}`;
  $("clip-latency").textContent = `${out.latency_ms} ms`;
  $("conf-bar").style.width = `${Math.round(out.confidence * 100)}%`;
  $("conf-label").textContent = `güven: %${Math.round(out.confidence * 100)}`;
  $("clip-reason").textContent = out.reason;
  $("clip-transcript").textContent = clip.transcript;
  $("cmd-card").hidden = !clip.command;
  $("clip-cmd").textContent = clip.command;
  $("clip-json").textContent = JSON.stringify(out, null, 2);

  const li = document.createElement("li");
  li.innerHTML = "<b></b> → <code></code>";
  li.querySelector("b").textContent = query || "(boş)";
  li.querySelector("code").textContent = `${out.clip_id} · ${out.latency_ms} ms`;
  $("history").prepend(li);
}

async function playAnswer(clipId) {
  answer.src = `/clips/${clipId}.mp4`;
  answer.muted = !soundOn;
  await new Promise((resolve) => {
    answer.addEventListener("canplay", resolve, { once: true });
    answer.addEventListener("error", resolve, { once: true });
  });
  stage.classList.remove("thinking");
  stage.classList.add("playing");
  loop.muted = true;
  setStatus(`▶ ${catalog.by_id[clipId].title}`);
  try { await answer.play(); } catch { /* otomatik oynatma engeli: kontroller yine çalışır */ }
}

answer.addEventListener("ended", () => {
  stage.classList.remove("playing");
  setStatus("Başka bir Git kazası? Yaz, triyaj edelim.");
  loop.play().catch(() => {});
});

$("ask").addEventListener("submit", async (e) => {
  e.preventDefault();
  const query = $("query").value.trim();
  $("send").disabled = true;
  answer.pause();
  stage.classList.remove("playing");
  stage.classList.add("thinking");
  setStatus("Triyaj yapılıyor… nöbetçi hekim geliyor", true);
  loop.currentTime = 0;
  loop.muted = !soundOn;
  loop.play().catch(() => {});

  const [out] = await Promise.all([routeQuery(query), sleep(MIN_WAIT_MS)]);
  showDecision(out, query);
  await playAnswer(out.clip_id);
  $("send").disabled = false;
});

$("sound").addEventListener("click", () => {
  soundOn = !soundOn;
  const btn = $("sound");
  btn.setAttribute("aria-pressed", String(soundOn));
  btn.textContent = soundOn ? "🔊 Ses açık" : "🔇 Ses kapalı";
  answer.muted = !soundOn;
  if (stage.classList.contains("thinking")) loop.muted = !soundOn;
});

for (const q of EXAMPLES) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = q;
  b.addEventListener("click", () => { $("query").value = q; $("ask").requestSubmit(); });
  $("chips").append(b);
}

loadCatalog();
