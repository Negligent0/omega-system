/**
 * OMEGA System — Three.js 3B Yapay Zeka Külliyesi ve HUD Kontrolcüsü
 * MacBook Air M1 için düşük enerji / yüksek akıcılık (low-poly + capped DPR) optimizasyonu.
 */

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("canvas-container");

// --- Three.js Sahne Kurulumu ---
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x070b11);
scene.fog = new THREE.FogExp2(0x070b11, 0.0085);

const camera = new THREE.PerspectiveCamera(
  48,
  window.innerWidth / window.innerHeight,
  0.1,
  300
);
camera.position.set(0, 36, 48);

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxPolarAngle = Math.PI / 2.15;
controls.minDistance = 14;
controls.maxDistance = 95;

// --- Işıklandırma (Overwatch / Aperture Atmosferi) ---
scene.add(new THREE.AmbientLight(0x94a3b8, 0.85));

const dirLight = new THREE.DirectionalLight(0xe2e8f0, 1.35);
dirLight.position.set(28, 45, 26);
dirLight.castShadow = true;
dirLight.shadow.mapSize.set(1024, 1024);
dirLight.shadow.camera.left = -45;
dirLight.shadow.camera.right = 45;
dirLight.shadow.camera.top = 45;
dirLight.shadow.camera.bottom = -45;
scene.add(dirLight);

const coreGlow = new THREE.PointLight(0xf97316, 2.2, 32);
coreGlow.position.set(0, 11, 0);
scene.add(coreGlow);

// --- Zemin ve Kampüs Izgarası ---
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(54, 48),
  new THREE.MeshStandardMaterial({ color: 0x0d1522, roughness: 0.92, metalness: 0.08 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const grid = new THREE.GridHelper(96, 32, 0x1e3a5f, 0x111c2e);
grid.position.y = 0.02;
scene.add(grid);

// Kampüs ana yol halkası
const ringPath = new THREE.Mesh(
  new THREE.RingGeometry(13.5, 15.2, 48),
  new THREE.MeshBasicMaterial({ color: 0x1e293b, side: THREE.DoubleSide })
);
ringPath.rotation.x = -Math.PI / 2;
ringPath.position.y = 0.04;
scene.add(ringPath);

// --- Dinamik Gruplar ---
const buildingsGroup = new THREE.Group();
const parcelsGroup = new THREE.Group();
const agentsGroup = new THREE.Group();
scene.add(buildingsGroup, parcelsGroup, agentsGroup);

const clickableObjects = [];
const buildingLocations = new Map();
const agentMeshes = new Map();
let rotatingCoreRing = null;

function createLabelSprite(text, color = "#e2e8f0") {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 56;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(7, 11, 17, 0.78)";
  ctx.fillRect(8, 8, 240, 40);
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.strokeRect(8, 8, 240, 40);
  ctx.fillStyle = "#f8fafc";
  ctx.font = "600 18px monospace";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text.slice(0, 22), 128, 28);

  const texture = new THREE.CanvasTexture(canvas);
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false })
  );
  sprite.scale.set(5.4, 1.2, 1);
  return sprite;
}

function clearGroup(group) {
  while (group.children.length > 0) {
    group.remove(group.children[0]);
  }
}

function buildCampusStructures(buildings, parcels) {
  clearGroup(buildingsGroup);
  clearGroup(parcelsGroup);
  buildingLocations.clear();
  clickableObjects.length = 0;
  rotatingCoreRing = null;

  // 12 Dinamik Parsel Pad'i
  for (const parcel of parcels) {
    const padColor = parcel.occupied ? 0xfacc15 : 0x38bdf8;
    const pad = new THREE.Mesh(
      new THREE.CylinderGeometry(2.6, 2.9, 0.25, 6),
      new THREE.MeshStandardMaterial({
        color: 0x0f172a,
        emissive: padColor,
        emissiveIntensity: parcel.occupied ? 0.28 : 0.12,
        roughness: 0.6,
      })
    );
    pad.position.set(parcel.pos_x, 0.12, parcel.pos_z);
    parcelsGroup.add(pad);

    if (!parcel.occupied) {
      const label = createLabelSprite(`PARSEL #${parcel.index + 1}`, "#38bdf8");
      label.position.set(parcel.pos_x, 1.8, parcel.pos_z);
      parcelsGroup.add(label);
    }
  }

  // Binaları inşa et
  for (const b of buildings) {
    const grp = new THREE.Group();
    grp.position.set(b.pos_x, 0, b.pos_z);
    buildingLocations.set(b.name, new THREE.Vector3(b.pos_x, 0, b.pos_z));
    const accent = new THREE.Color(b.color || "#38bdf8");

    let labelY = 5.4;

    if (b.name === "Rektörlük Meclis Salonu") {
      // Merkezi Overwatch / Aperture Citadel
      const base = new THREE.Mesh(
        new THREE.CylinderGeometry(4.8, 5.8, 4.2, 8),
        new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.45, roughness: 0.4 })
      );
      base.position.y = 2.1;
      base.castShadow = true;
      grp.add(base);

      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(3.6, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2),
        new THREE.MeshStandardMaterial({
          color: 0x0f172a,
          emissive: accent,
          emissiveIntensity: 0.35,
          metalness: 0.6,
          roughness: 0.25,
        })
      );
      dome.position.y = 4.2;
      grp.add(dome);

      const spire = new THREE.Mesh(
        new THREE.ConeGeometry(0.65, 4.5, 6),
        new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 0.5 })
      );
      spire.position.y = 9.4;
      grp.add(spire);

      rotatingCoreRing = new THREE.Mesh(
        new THREE.TorusGeometry(6.4, 0.14, 10, 48),
        new THREE.MeshBasicMaterial({ color: 0xf97316 })
      );
      rotatingCoreRing.rotation.x = Math.PI / 2;
      rotatingCoreRing.position.y = 5.8;
      grp.add(rotatingCoreRing);
      labelY = 12.6;
    } else if (b.name === "Cami") {
      // Cami: Ana gövde + kubbe + zarif minare
      const hall = new THREE.Mesh(
        new THREE.BoxGeometry(5.2, 3.0, 5.2),
        new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.6 })
      );
      hall.position.y = 1.5;
      hall.castShadow = true;
      grp.add(hall);

      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(2.3, 20, 14, 0, Math.PI * 2, 0, Math.PI / 2),
        new THREE.MeshStandardMaterial({
          color: 0x10b981,
          emissive: 0x059669,
          emissiveIntensity: 0.3,
          roughness: 0.35,
        })
      );
      dome.position.y = 3.0;
      grp.add(dome);

      const minaret = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.42, 7.2, 10),
        new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.5 })
      );
      minaret.position.set(2.8, 3.6, -2.4);
      minaret.castShadow = true;
      grp.add(minaret);

      const tip = new THREE.Mesh(
        new THREE.ConeGeometry(0.38, 1.3, 10),
        new THREE.MeshStandardMaterial({ color: 0x10b981, emissive: 0x10b981, emissiveIntensity: 0.4 })
      );
      tip.position.set(2.8, 7.8, -2.4);
      grp.add(tip);
      labelY = 9.2;
    } else if (b.category === "social") {
      // OMEGA Cafe & OMEGA Restaurant
      const pavilion = new THREE.Mesh(
        new THREE.CylinderGeometry(3.2, 3.5, 2.8, 6),
        new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.3, roughness: 0.5 })
      );
      pavilion.position.y = 1.4;
      pavilion.castShadow = true;
      grp.add(pavilion);

      const roof = new THREE.Mesh(
        new THREE.ConeGeometry(3.8, 1.4, 6),
        new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 0.25 })
      );
      roof.position.y = 3.5;
      grp.add(roof);
      labelY = 5.4;
    } else if (b.category === "dynamic") {
      // egabot-Building tarafından inşa edilen dinamik bina
      const tower = new THREE.Mesh(
        new THREE.CylinderGeometry(1.9, 2.3, 5.4, 8),
        new THREE.MeshStandardMaterial({
          color: 0x1e293b,
          emissive: accent,
          emissiveIntensity: 0.22,
          metalness: 0.5,
          roughness: 0.35,
        })
      );
      tower.position.y = 2.7;
      tower.castShadow = true;
      grp.add(tower);

      const beacon = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.9),
        new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 0.7 })
      );
      beacon.position.y = 6.3;
      grp.add(beacon);
      labelY = 8.0;
    } else {
      // Fakülte binaları
      const block = new THREE.Mesh(
        new THREE.BoxGeometry(4.4, 3.2, 4.0),
        new THREE.MeshStandardMaterial({ color: 0x172033, metalness: 0.35, roughness: 0.5 })
      );
      block.position.y = 1.6;
      block.castShadow = true;
      grp.add(block);

      const trim = new THREE.Mesh(
        new THREE.BoxGeometry(4.5, 0.28, 4.1),
        new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 0.45 })
      );
      trim.position.y = 3.3;
      grp.add(trim);
      labelY = 4.9;
    }

    const label = createLabelSprite(b.name, b.color || "#38bdf8");
    label.position.set(0, labelY, 0);
    grp.add(label);

    grp.userData = { type: "building", payload: b };
    grp.traverse((obj) => {
      if (obj.isMesh) {
        obj.userData = { type: "building", payload: b };
        clickableObjects.push(obj);
      }
    });
    buildingsGroup.add(grp);
  }
}

function syncEgabotMeshes(egabots) {
  const activeNames = new Set(egabots.map((a) => a.name));
  for (const [name, obj] of agentMeshes.entries()) {
    if (!activeNames.has(name)) {
      agentsGroup.remove(obj.group);
      agentMeshes.delete(name);
    }
  }

  egabots.forEach((ag, idx) => {
    const locVec = buildingLocations.get(ag.current_location) || new THREE.Vector3(0, 0, 0);
    const angle = (idx / Math.max(1, egabots.length)) * Math.PI * 2;
    const offsetRadius = ag.current_location === "Rektörlük Meclis Salonu" ? 7.2 : 4.2;
    const target = new THREE.Vector3(
      locVec.x + Math.cos(angle) * offsetRadius,
      0,
      locVec.z + Math.sin(angle) * offsetRadius
    );

    if (!agentMeshes.has(ag.name)) {
      const grp = new THREE.Group();
      const color = new THREE.Color(ag.color || "#38bdf8");

      const body = new THREE.Mesh(
        new THREE.CapsuleGeometry(0.45, 0.8, 6, 12),
        new THREE.MeshStandardMaterial({
          color,
          emissive: color,
          emissiveIntensity: 0.35,
          roughness: 0.35,
        })
      );
      body.position.y = 1.05;
      body.castShadow = true;
      grp.add(body);

      const visor = new THREE.Mesh(
        new THREE.SphereGeometry(0.28, 12, 10),
        new THREE.MeshBasicMaterial({ color: 0xffffff })
      );
      visor.position.set(0, 1.35, 0.32);
      grp.add(visor);

      const label = createLabelSprite(ag.name, ag.color || "#38bdf8");
      label.scale.set(4.2, 0.95, 1);
      label.position.set(0, 2.45, 0);
      grp.add(label);

      grp.position.copy(target);
      agentsGroup.add(grp);
      agentMeshes.set(ag.name, { group: grp, target, phase: idx * 0.9, data: ag });
    } else {
      const entry = agentMeshes.get(ag.name);
      entry.target.copy(target);
      entry.data = ag;
    }

    const entry = agentMeshes.get(ag.name);
    entry.group.traverse((obj) => {
      if (obj.isMesh) {
        obj.userData = { type: "egabot", payload: ag };
        clickableObjects.push(obj);
      }
    });
  });
}

// --- Raycasting (Tıklayarak İnceleme) ---
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

renderer.domElement.addEventListener("pointerdown", async (ev) => {
  pointer.x = (ev.clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(ev.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(clickableObjects, false);
  if (!hits.length) return;

  const { type, payload } = hits[0].object.userData || {};
  if (type === "building") {
    setOverwatchText(
      `[TESİS: ${payload.name}] ${payload.description} (İnşa: ${payload.built_by})`
    );
  } else if (type === "egabot") {
    try {
      const res = await fetch(`/api/egabots/${encodeURIComponent(payload.name)}/memory`);
      const data = await res.json();
      setOverwatchText(
        `[${payload.name} | ${payload.tag} | Konum: ${payload.current_location}]\n${data.recent_memory || payload.domain}`
      );
    } catch {
      setOverwatchText(`[${payload.name}] ${payload.domain}`);
    }
  }
});

// --- Animasyon Döngüsü ---
const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();

  if (rotatingCoreRing) {
    rotatingCoreRing.rotation.z = t * 0.35;
  }

  for (const entry of agentMeshes.values()) {
    entry.group.position.lerp(entry.target, 0.035);
    entry.group.position.y = Math.sin(t * 2.4 + entry.phase) * 0.12;
  }

  controls.update();
  renderer.render(scene, camera);
}
animate();

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// --- HUD ve API Entegrasyonu ---
const overwatchTextEl = document.getElementById("overwatch-text");
const telemetryEl = document.getElementById("model-telemetry");
const quotaPill = document.getElementById("quota-pill");
const parcelPill = document.getElementById("parcel-pill");
const wsPill = document.getElementById("ws-pill");
const agentListEl = document.getElementById("agent-list");
const agentCountLabel = document.getElementById("agent-count-label");
const councilLogsEl = document.getElementById("council-logs");
const socialLogsEl = document.getElementById("social-logs");
const councilInput = document.getElementById("council-input");
const btnSendCouncil = document.getElementById("btn-send-council");
const btnCatchUp = document.getElementById("btn-catchup");
const btnWsAuth = document.getElementById("btn-ws-auth");

function setOverwatchText(text) {
  overwatchTextEl.textContent = text;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function renderHUD(state) {
  telemetryEl.textContent =
    `MODEL: ${state.llm.last_model_used} | ÇAĞRI: ${state.llm.total_api_calls} | TOKEN: ${state.llm.total_tokens_used} | YASAK: gemini-3.8-flash`;

  quotaPill.textContent = `EGABOT: ${state.active_count}/${state.max_egabots}`;
  parcelPill.textContent = `PARSEL: ${state.occupied_parcels}/${state.total_parcels}`;
  agentCountLabel.textContent = `${state.active_count} / ${state.max_egabots}`;

  if (state.workspace.connected) {
    wsPill.textContent = "WORKSPACE: AKTİF";
    wsPill.className = "pill active";
    btnWsAuth.textContent = "Workspace Bağlı";
    btnWsAuth.disabled = true;
  } else {
    wsPill.textContent =
      state.workspace.mode === "awaiting_oauth" ? "WORKSPACE: OAUTH BEKLİYOR" : "WORKSPACE: PASİF";
    wsPill.className = "pill passive";
    btnWsAuth.disabled = false;
  }

  // Egabot listesi
  agentListEl.innerHTML = state.egabots
    .map(
      (ag) => `
      <div class="agent-item" data-agent="${escapeHtml(ag.name)}">
        <div>
          <span class="dot" style="background:${escapeHtml(ag.color)}"></span>
          <strong>${escapeHtml(ag.name)}</strong>
          <div style="font-size:10px;color:#94a3b8;margin-left:14px;">${escapeHtml(ag.tag)} · K${ag.depth}</div>
        </div>
        <span class="loc-tag">${escapeHtml(ag.current_location.split(" ")[0])}</span>
      </div>`
    )
    .join("");

  agentListEl.querySelectorAll(".agent-item").forEach((el) => {
    el.addEventListener("click", async () => {
      const name = el.dataset.agent;
      const res = await fetch(`/api/egabots/${encodeURIComponent(name)}/memory`);
      const data = await res.json();
      setOverwatchText(`[${name}] ${data.recent_memory || data.egabot.domain}`);
    });
  });

  // Meclis günlükleri
  if (!state.council_logs.length) {
    councilLogsEl.innerHTML =
      '<div class="log-entry">Henüz Rektörlük Meclisi oturumu yapılmadı. Soldaki panelden ilk görevi gönderin.</div>';
  } else {
    councilLogsEl.innerHTML = state.council_logs
      .map((log) => {
        const opinions = log.council_response?.member_opinions || {};
        const opHtml = Object.entries(opinions)
          .slice(0, 4)
          .map(
            ([k, v]) =>
              `<div style="margin-top:4px;font-size:11px;color:#cbd5e1;"><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</div>`
          )
          .join("");
        return `
          <div class="log-entry">
            <div class="log-meta">#${log.id} · ${escapeHtml(log.model_used)} · ${log.tokens_used} tok${log.workspace_used ? " · WS" : ""}</div>
            <div style="color:#fdba74;margin-bottom:4px;"><strong>Karar:</strong> ${escapeHtml(log.omega_verdict)}</div>
            <div style="font-size:10.5px;color:#94a3b8;"><strong>Forums Önergesi:</strong> ${escapeHtml(log.forums_proposal)}</div>
            ${opHtml}
          </div>`;
      })
      .join("");
  }

  // Sosyal yaşam günlükleri
  if (!state.social_chats.length) {
    socialLogsEl.innerHTML =
      '<div class="log-entry">Sosyal mekanlarda henüz kayıt yok. Catch-Up veya mekan düğmelerini kullanın.</div>';
  } else {
    socialLogsEl.innerHTML = state.social_chats
      .map(
        (chat) => `
        <div class="log-entry">
          <div class="log-meta">${escapeHtml(chat.venue)} · ${escapeHtml((chat.participants || []).join(" & "))}</div>
          <div>${escapeHtml(chat.dialogue)}</div>
        </div>`
      )
      .join("");
  }
}

async function refreshState() {
  const res = await fetch("/api/state");
  const state = await res.json();
  buildCampusStructures(state.buildings, state.parcels);
  syncEgabotMeshes(state.egabots);
  renderHUD(state);

  if (state.startup_catchup?.triggered && state.startup_catchup?.passive_research_summary) {
    setOverwatchText(`CATCH-UP: ${state.startup_catchup.passive_research_summary}`);
  }
}

btnSendCouncil.addEventListener("click", async () => {
  const prompt = councilInput.value.trim();
  if (!prompt) return;
  btnSendCouncil.disabled = true;
  setOverwatchText("egabot-Forums bilimsel ön filtreden geçiriyor, ardından Rektörlük Meclisi toplanıyor...");
  try {
    const res = await fetch("/api/council", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    const data = await res.json();
    let msg = data.omega_verdict || "Meclis oturumu tamamlandı.";
    if (data.spawn_report?.created) {
      msg += ` | YENİ ALT EGABOT: ${data.spawn_report.egabot.name}`;
    }
    if (data.building_report?.constructed) {
      msg += ` | YENİ BİNA: ${data.building_report.building.name}`;
    }
    setOverwatchText(msg);
    councilInput.value = "";
    await refreshState();
  } catch (err) {
    setOverwatchText(`Hata: ${err.message}`);
  } finally {
    btnSendCouncil.disabled = false;
  }
});

btnCatchUp.addEventListener("click", async () => {
  btnCatchUp.disabled = true;
  setOverwatchText("Uyuyan Külliye Catch-Up motoru çalıştırılıyor (Katman 2 tek çağrı)...");
  try {
    const res = await fetch("/api/catchup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ force: true }),
    });
    const data = await res.json();
    setOverwatchText(data.passive_research_summary || data.message || "Catch-Up tamamlandı.");
    await refreshState();
  } finally {
    btnCatchUp.disabled = false;
  }
});

btnWsAuth.addEventListener("click", async () => {
  btnWsAuth.disabled = true;
  setOverwatchText("Google Workspace OAuth akışı başlatılıyor...");
  try {
    const res = await fetch("/api/workspace/auth", { method: "POST" });
    const data = await res.json();
    setOverwatchText(data.message || "Workspace durumu güncellendi.");
    await refreshState();
  } finally {
    btnWsAuth.disabled = false;
  }
});

document.querySelectorAll(".venue-bar .btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const venue = btn.dataset.venue;
    btn.disabled = true;
    setOverwatchText(`${venue} dinleniyor (Katman 2)...`);
    try {
      const res = await fetch("/api/social", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ venue }),
      });
      const data = await res.json();
      setOverwatchText(`[${data.venue}] ${data.dialogue}`);
      await refreshState();
    } finally {
      btn.disabled = false;
    }
  });
});

refreshState();
