/**
 * OMEGA System — Three.js 3B Yapay Zeka Külliyesi ve Çevre Düzenlemesi
 * MacBook Air M1 optimizasyonu: düşük çekim çağrısı (InstancedMesh), 256px prosedürel doku,
 * capped DPR (<= 1.5), low-power WebGL ve Gündüz / Gün Batımı / Gece ışık modları.
 */

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("canvas-container");

// --- Işık ve Atmosfer Profilleri (0 ekstra GPU yükü) ---
const LIGHTING_PRESETS = {
  dusk: {
    label: "Gün Batımı",
    sky: 0x162235,
    fog: 0x162235,
    fogDensity: 0.0068,
    hemiSky: 0xffd2a6,
    hemiGround: 0x1f3628,
    hemiIntensity: 0.95,
    sunColor: 0xffb878,
    sunIntensity: 1.45,
    sunPos: [36, 26, 28],
    lampEmissive: 1.15,
    coreIntensity: 2.0,
  },
  day: {
    label: "Gündüz",
    sky: 0x89b7d8,
    fog: 0x9ac1dc,
    fogDensity: 0.0045,
    hemiSky: 0xdff2ff,
    hemiGround: 0x3b5e3f,
    hemiIntensity: 1.15,
    sunColor: 0xfff7e6,
    sunIntensity: 1.65,
    sunPos: [28, 48, 22],
    lampEmissive: 0.18,
    coreIntensity: 0.9,
  },
  night: {
    label: "Gece",
    sky: 0x070b12,
    fog: 0x070b12,
    fogDensity: 0.0085,
    hemiSky: 0x475569,
    hemiGround: 0x0b1510,
    hemiIntensity: 0.55,
    sunColor: 0x93c5fd,
    sunIntensity: 0.75,
    sunPos: [-26, 38, -24],
    lampEmissive: 1.85,
    coreIntensity: 2.6,
  },
};
const PRESET_ORDER = ["dusk", "day", "night"];
let currentPresetIdx = 0;

// --- Three.js Sahne Kurulumu ---
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(
  46,
  window.innerWidth / window.innerHeight,
  0.1,
  300
);
camera.position.set(0, 34, 48);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  powerPreference: "low-power",
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxPolarAngle = Math.PI / 2.12;
controls.minDistance = 14;
controls.maxDistance = 95;

// --- Işıklandırma ---
const hemiLight = new THREE.HemisphereLight(0xffd2a6, 0x1f3628, 0.95);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xffb878, 1.45);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(1024, 1024);
sunLight.shadow.bias = -0.0005;
sunLight.shadow.camera.left = -48;
sunLight.shadow.camera.right = 48;
sunLight.shadow.camera.top = 48;
sunLight.shadow.camera.bottom = -48;
scene.add(sunLight);

const coreGlow = new THREE.PointLight(0xf97316, 2.0, 28);
coreGlow.position.set(0, 10.5, 0);
scene.add(coreGlow);

// --- Hafif 256x256 Prosedürel Çim Dokusu (~0.2 MB VRAM) ---
function createGrassTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#2b4632";
  ctx.fillRect(0, 0, 256, 256);

  // Deterministik hafif organik ton varyasyonu
  let seed = 42;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
  for (let i = 0; i < 1600; i++) {
    const x = rand() * 256;
    const y = rand() * 256;
    const r = 1 + rand() * 3.5;
    const shade = rand() > 0.5 ? "rgba(63, 104, 68, 0.28)" : "rgba(26, 46, 31, 0.25)";
    ctx.fillStyle = shade;
    ctx.fillRect(x, y, r, r);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(14, 14);
  return tex;
}

// --- Doğal Kampüs Zemini, Meydan, Yansıtıcı Havuz ve Yollar ---
const grassMat = new THREE.MeshStandardMaterial({
  map: createGrassTexture(),
  roughness: 0.94,
  metalness: 0.02,
});
const ground = new THREE.Mesh(new THREE.CircleGeometry(58, 56), grassMat);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

// Taş kaplı merkezi Rektörlük Meydanı
const stoneMat = new THREE.MeshStandardMaterial({
  color: 0x334155,
  roughness: 0.85,
  metalness: 0.08,
});
const plaza = new THREE.Mesh(new THREE.CylinderGeometry(11.4, 11.8, 0.16, 40), stoneMat);
plaza.position.y = 0.08;
plaza.receiveShadow = true;
scene.add(plaza);

// Rektörlük çevresi ince yansıtıcı su halkası
const waterRing = new THREE.Mesh(
  new THREE.RingGeometry(6.3, 8.2, 48),
  new THREE.MeshStandardMaterial({
    color: 0x1e4e68,
    roughness: 0.16,
    metalness: 0.55,
  })
);
waterRing.rotation.x = -Math.PI / 2;
waterRing.position.y = 0.17;
scene.add(waterRing);

// Ana kampüs ring yolu (taş yürüyüş halkası)
const ringPath = new THREE.Mesh(
  new THREE.RingGeometry(13.6, 15.8, 56),
  new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.88 })
);
ringPath.rotation.x = -Math.PI / 2;
ringPath.position.y = 0.05;
ringPath.receiveShadow = true;
scene.add(ringPath);

// 4 ana eksen yürüyüş yolu (Kuzey-Güney-Doğu-Batı + çapraz bağlantılar)
const pathMat = new THREE.MeshStandardMaterial({ color: 0x3f4e63, roughness: 0.9 });
for (let i = 0; i < 4; i++) {
  const angle = (i * Math.PI) / 4;
  const walkway = new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.06, 68), pathMat);
  walkway.position.y = 0.03;
  walkway.rotation.y = angle;
  walkway.receiveShadow = true;
  scene.add(walkway);
}

// --- 2026-Dönemi Yükseltilmiş Fütüristik Çevre Duvarları & Kapılar (Instanced) ---
const lampHeadMat = new THREE.MeshStandardMaterial({
  color: 0xfef3c7,
  emissive: 0xf59e0b,
  emissiveIntensity: 1.15,
  roughness: 0.25,
});

function buildPerimeterWallsAndLamps() {
  const wallRadius = 43.5;
  const totalSegs = 32;
  const wallGeo = new THREE.BoxGeometry(8.2, 2.3, 0.85);
  const wallMat = new THREE.MeshStandardMaterial({
    color: 0x263244,
    roughness: 0.65,
    metalness: 0.25,
  });
  const trimGeo = new THREE.BoxGeometry(8.25, 0.16, 0.95);
  const trimMat = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    emissive: 0x0ea5e9,
    emissiveIntensity: 0.45,
  });

  // 4 ana kapı boşluğu bırak (0, 8, 16, 24)
  const wallIndices = [];
  for (let i = 0; i < totalSegs; i++) {
    if (i % 8 !== 0) wallIndices.push(i);
  }
  const wallsInst = new THREE.InstancedMesh(wallGeo, wallMat, wallIndices.length);
  const trimsInst = new THREE.InstancedMesh(trimGeo, trimMat, wallIndices.length);
  wallsInst.castShadow = true;
  wallsInst.receiveShadow = true;

  const dummy = new THREE.Object3D();
  wallIndices.forEach((segIdx, idx) => {
    const a = (segIdx / totalSegs) * Math.PI * 2;
    dummy.position.set(Math.cos(a) * wallRadius, 1.15, Math.sin(a) * wallRadius);
    dummy.rotation.set(0, -a + Math.PI / 2, 0);
    dummy.updateMatrix();
    wallsInst.setMatrixAt(idx, dummy.matrix);

    dummy.position.y = 2.35;
    dummy.updateMatrix();
    trimsInst.setMatrixAt(idx, dummy.matrix);
  });
  scene.add(wallsInst, trimsInst);

  // 4 ana giriş kapısı kemeri
  for (let g = 0; g < 4; g++) {
    const a = (g * Math.PI) / 2;
    const gate = new THREE.Group();
    gate.position.set(Math.cos(a) * wallRadius, 0, Math.sin(a) * wallRadius);
    gate.rotation.y = -a + Math.PI / 2;

    const pLeft = new THREE.Mesh(new THREE.BoxGeometry(0.9, 4.2, 1.1), wallMat);
    pLeft.position.set(-3.6, 2.1, 0);
    pLeft.castShadow = true;
    const pRight = pLeft.clone();
    pRight.position.x = 3.6;

    const lintel = new THREE.Mesh(new THREE.BoxGeometry(8.4, 0.65, 1.2), wallMat);
    lintel.position.set(0, 4.3, 0);
    const glowBar = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.14, 1.25), trimMat);
    glowBar.position.set(0, 3.95, 0);

    gate.add(pLeft, pRight, lintel, glowBar);
    scene.add(gate);
  }

  // Ring yolu boyunca 16 minimalist güneş enerjili kampüs lambası (Instanced -> 2 draw call)
  const lampCount = 16;
  const poleGeo = new THREE.CylinderGeometry(0.08, 0.11, 2.5, 6);
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.5, roughness: 0.4 });
  const headGeo = new THREE.SphereGeometry(0.22, 8, 8);

  const poles = new THREE.InstancedMesh(poleGeo, poleMat, lampCount);
  const heads = new THREE.InstancedMesh(headGeo, lampHeadMat, lampCount);

  for (let i = 0; i < lampCount; i++) {
    const a = (i / lampCount) * Math.PI * 2 + 0.18;
    const r = 16.4;
    dummy.position.set(Math.cos(a) * r, 1.25, Math.sin(a) * r);
    dummy.rotation.set(0, 0, 0);
    dummy.updateMatrix();
    poles.setMatrixAt(i, dummy.matrix);

    dummy.position.y = 2.6;
    dummy.updateMatrix();
    heads.setMatrixAt(i, dummy.matrix);
  }
  scene.add(poles, heads);
}
buildPerimeterWallsAndLamps();

// --- InstancedMesh Ağaçlar ve Çalılar (Binalar & 12 Parsel ile Çakışmaz) ---
function buildCampusFoliage(avoidPoints) {
  const isClear = (x, z, minDist) => {
    const r = Math.hypot(x, z);
    if (r < 11.8 || r > 40.5) return false;
    if (r > 13.0 && r < 16.8) return false; // ring yolu boş kalsın
    if (Math.abs(x) < 2.1 || Math.abs(z) < 2.1) return false; // ana yollar boş kalsın
    for (const pt of avoidPoints) {
      if (Math.hypot(x - pt.x, z - pt.z) < (pt.r || minDist)) return false;
    }
    return true;
  };

  // Deterministik yerleşim (her açılışta düzenli, doğal peyzaj)
  let seed = 2026;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };

  const treeSpots = [];
  for (let tries = 0; tries < 500 && treeSpots.length < 48; tries++) {
    const angle = rand() * Math.PI * 2;
    const radius = 17.5 + rand() * 22.5;
    const x = Math.cos(angle) * radius;
    const z = Math.sin(angle) * radius;
    if (!isClear(x, z, 5.2)) continue;
    if (treeSpots.some((t) => Math.hypot(x - t.x, z - t.z) < 3.4)) continue;
    treeSpots.push({ x, z, scale: 0.78 + rand() * 0.52, type: rand() > 0.45 ? "pine" : "oak" });
  }

  const trunkGeo = new THREE.CylinderGeometry(0.16, 0.26, 1.5, 6);
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x5c4033, roughness: 0.92 });
  const pineGeo = new THREE.ConeGeometry(1.15, 3.2, 7);
  const pineMat = new THREE.MeshStandardMaterial({ color: 0x245536, roughness: 0.88 });
  const oakGeo = new THREE.DodecahedronGeometry(1.25, 0);
  const oakMat = new THREE.MeshStandardMaterial({ color: 0x356e43, roughness: 0.86 });

  const pines = treeSpots.filter((t) => t.type === "pine");
  const oaks = treeSpots.filter((t) => t.type === "oak");

  const trunksInst = new THREE.InstancedMesh(trunkGeo, trunkMat, treeSpots.length);
  const pinesInst = new THREE.InstancedMesh(pineGeo, pineMat, Math.max(1, pines.length));
  const oaksInst = new THREE.InstancedMesh(oakGeo, oakMat, Math.max(1, oaks.length));
  trunksInst.castShadow = true;
  pinesInst.castShadow = true;
  oaksInst.castShadow = true;

  const dummy = new THREE.Object3D();
  treeSpots.forEach((t, i) => {
    dummy.position.set(t.x, 0.75 * t.scale, t.z);
    dummy.scale.setScalar(t.scale);
    dummy.rotation.set(0, rand() * Math.PI, 0);
    dummy.updateMatrix();
    trunksInst.setMatrixAt(i, dummy.matrix);
  });

  pines.forEach((t, i) => {
    dummy.position.set(t.x, 2.75 * t.scale, t.z);
    dummy.scale.setScalar(t.scale);
    dummy.rotation.set(0, rand() * Math.PI, 0);
    dummy.updateMatrix();
    pinesInst.setMatrixAt(i, dummy.matrix);
  });

  oaks.forEach((t, i) => {
    dummy.position.set(t.x, 2.45 * t.scale, t.z);
    dummy.scale.set(t.scale * 1.1, t.scale * 0.88, t.scale * 1.1);
    dummy.rotation.set(0, rand() * Math.PI, 0);
    dummy.updateMatrix();
    oaksInst.setMatrixAt(i, dummy.matrix);
  });

  // 28 alçak süs çalısı (tek InstancedMesh)
  const bushGeo = new THREE.IcosahedronGeometry(0.65, 0);
  const bushMat = new THREE.MeshStandardMaterial({ color: 0x3f7a4c, roughness: 0.9 });
  const bushSpots = [];
  for (let tries = 0; tries < 250 && bushSpots.length < 28; tries++) {
    const a = rand() * Math.PI * 2;
    const r = 12.2 + rand() * 26.0;
    const x = Math.cos(a) * r;
    const z = Math.sin(a) * r;
    if (!isClear(x, z, 4.2)) continue;
    bushSpots.push({ x, z, s: 0.65 + rand() * 0.55 });
  }
  const bushesInst = new THREE.InstancedMesh(bushGeo, bushMat, Math.max(1, bushSpots.length));
  bushSpots.forEach((b, i) => {
    dummy.position.set(b.x, 0.36 * b.s, b.z);
    dummy.scale.set(b.s * 1.2, b.s * 0.75, b.s * 1.2);
    dummy.rotation.set(0, rand() * Math.PI, 0);
    dummy.updateMatrix();
    bushesInst.setMatrixAt(i, dummy.matrix);
  });

  const grp = new THREE.Group();
  grp.add(trunksInst, pinesInst, oaksInst, bushesInst);
  return grp;
}

// --- Dinamik Gruplar ---
const buildingsGroup = new THREE.Group();
const parcelsGroup = new THREE.Group();
const foliageGroup = new THREE.Group();
const agentsGroup = new THREE.Group();
scene.add(buildingsGroup, parcelsGroup, foliageGroup, agentsGroup);

const clickableObjects = [];
const buildingLocations = new Map();
const agentMeshes = new Map();
let rotatingCoreRing = null;
let foliageInitialized = false;

function createLabelSprite(text, color = "#e2e8f0") {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 56;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(7, 11, 17, 0.8)";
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
  sprite.scale.set(5.2, 1.15, 1);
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
      new THREE.CylinderGeometry(2.6, 2.9, 0.22, 6),
      new THREE.MeshStandardMaterial({
        color: 0x1e293b,
        emissive: padColor,
        emissiveIntensity: parcel.occupied ? 0.25 : 0.14,
        roughness: 0.65,
      })
    );
    pad.position.set(parcel.pos_x, 0.11, parcel.pos_z);
    pad.receiveShadow = true;
    parcelsGroup.add(pad);

    if (!parcel.occupied) {
      const label = createLabelSprite(`PARSEL #${parcel.index + 1}`, "#38bdf8");
      label.position.set(parcel.pos_x, 1.8, parcel.pos_z);
      parcelsGroup.add(label);
    }
  }

  // Binaları inşa et (2026-era cam, beton ve ışıklı şerit malzemeleri)
  const concreteMat = new THREE.MeshStandardMaterial({
    color: 0x2b3648,
    metalness: 0.22,
    roughness: 0.62,
  });
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x16293d,
    metalness: 0.72,
    roughness: 0.18,
  });
  const plinthMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.85 });

  for (const b of buildings) {
    const grp = new THREE.Group();
    grp.position.set(b.pos_x, 0, b.pos_z);
    buildingLocations.set(b.name, new THREE.Vector3(b.pos_x, 0, b.pos_z));
    const accent = new THREE.Color(b.color || "#38bdf8");
    const accentMat = new THREE.MeshStandardMaterial({
      color: accent,
      emissive: accent,
      emissiveIntensity: 0.42,
      roughness: 0.3,
    });

    let labelY = 5.4;

    if (b.name === "Rektörlük Meclis Salonu") {
      const base = new THREE.Mesh(new THREE.CylinderGeometry(4.8, 5.7, 4.0, 8), concreteMat);
      base.position.y = 2.0;
      base.castShadow = true;
      base.receiveShadow = true;
      grp.add(base);

      const glassBand = new THREE.Mesh(new THREE.CylinderGeometry(4.95, 5.15, 1.4, 8), glassMat);
      glassBand.position.y = 2.5;
      grp.add(glassBand);

      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(3.6, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2),
        new THREE.MeshStandardMaterial({
          color: 0x162032,
          emissive: accent,
          emissiveIntensity: 0.28,
          metalness: 0.55,
          roughness: 0.25,
        })
      );
      dome.position.y = 4.0;
      grp.add(dome);

      const spire = new THREE.Mesh(new THREE.ConeGeometry(0.6, 4.3, 6), accentMat);
      spire.position.y = 9.1;
      grp.add(spire);

      rotatingCoreRing = new THREE.Mesh(
        new THREE.TorusGeometry(6.3, 0.13, 10, 48),
        new THREE.MeshBasicMaterial({ color: 0xf97316 })
      );
      rotatingCoreRing.rotation.x = Math.PI / 2;
      rotatingCoreRing.position.y = 5.6;
      grp.add(rotatingCoreRing);
      labelY = 12.4;
    } else if (b.name === "Cami") {
      // Avlu tabanı
      const court = new THREE.Mesh(new THREE.BoxGeometry(7.8, 0.2, 7.8), plinthMat);
      court.position.y = 0.1;
      court.receiveShadow = true;
      grp.add(court);

      const hall = new THREE.Mesh(
        new THREE.BoxGeometry(5.2, 3.0, 5.2),
        new THREE.MeshStandardMaterial({ color: 0xdbe4ee, roughness: 0.72 })
      );
      hall.position.y = 1.65;
      hall.castShadow = true;
      grp.add(hall);

      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(2.3, 20, 14, 0, Math.PI * 2, 0, Math.PI / 2),
        new THREE.MeshStandardMaterial({
          color: 0x10b981,
          emissive: 0x059669,
          emissiveIntensity: 0.25,
          roughness: 0.35,
        })
      );
      dome.position.y = 3.15;
      grp.add(dome);

      const minaret = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.42, 7.4, 10),
        new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.55 })
      );
      minaret.position.set(2.9, 3.7, -2.5);
      minaret.castShadow = true;
      grp.add(minaret);

      const tip = new THREE.Mesh(new THREE.ConeGeometry(0.38, 1.3, 10), accentMat);
      tip.position.set(2.9, 8.0, -2.5);
      grp.add(tip);
      labelY = 9.4;
    } else if (b.category === "social") {
      // OMEGA Cafe & OMEGA Restaurant + açık hava teras şemsiyeleri
      const deck = new THREE.Mesh(new THREE.CylinderGeometry(4.6, 4.8, 0.2, 12), plinthMat);
      deck.position.y = 0.1;
      deck.receiveShadow = true;
      grp.add(deck);

      const pavilion = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 3.4, 2.7, 8), glassMat);
      pavilion.position.y = 1.5;
      pavilion.castShadow = true;
      grp.add(pavilion);

      const roof = new THREE.Mesh(new THREE.ConeGeometry(3.8, 1.35, 8), accentMat);
      roof.position.y = 3.5;
      grp.add(roof);

      // 2 küçük bahçe masası/şemsiyesi
      for (const offset of [
        [-3.4, 2.6],
        [3.4, 2.6],
      ]) {
        const umbPole = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 1.5, 6), plinthMat);
        umbPole.position.set(offset[0], 0.85, offset[1]);
        const umbTop = new THREE.Mesh(
          new THREE.ConeGeometry(0.9, 0.35, 6),
          new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.7 })
        );
        umbTop.position.set(offset[0], 1.65, offset[1]);
        grp.add(umbPole, umbTop);
      }
      labelY = 5.4;
    } else if (b.category === "dynamic") {
      const tower = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 2.3, 5.4, 8), concreteMat);
      tower.position.y = 2.7;
      tower.castShadow = true;
      grp.add(tower);

      const glassRing = new THREE.Mesh(new THREE.CylinderGeometry(2.05, 2.15, 1.6, 8), glassMat);
      glassRing.position.y = 3.4;
      grp.add(glassRing);

      const beacon = new THREE.Mesh(new THREE.OctahedronGeometry(0.85), accentMat);
      beacon.position.y = 6.3;
      grp.add(beacon);
      labelY = 8.0;
    } else {
      // 2026-era Fakülte binaları (kaide + beton gövde + cam cephe bandı + ışıklı çatı şeridi)
      const step = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.25, 4.8), plinthMat);
      step.position.y = 0.125;
      step.receiveShadow = true;
      grp.add(step);

      const block = new THREE.Mesh(new THREE.BoxGeometry(4.4, 3.2, 4.0), concreteMat);
      block.position.y = 1.85;
      block.castShadow = true;
      grp.add(block);

      const windowBand = new THREE.Mesh(new THREE.BoxGeometry(4.48, 1.1, 4.08), glassMat);
      windowBand.position.y = 2.1;
      grp.add(windowBand);

      const trim = new THREE.Mesh(new THREE.BoxGeometry(4.55, 0.24, 4.15), accentMat);
      trim.position.y = 3.55;
      grp.add(trim);
      labelY = 5.1;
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

  // Ağaçları ve çalıları yalnızca ilk yüklemede (bina & parsel koordinatlarını koruyarak) yerleştir
  if (!foliageInitialized) {
    const avoid = [
      ...buildings.map((b) => ({ x: b.pos_x, z: b.pos_z, r: b.name === "Cami" ? 7.2 : 5.8 })),
      ...parcels.map((p) => ({ x: p.pos_x, z: p.pos_z, r: 4.8 })),
    ];
    foliageGroup.add(buildCampusFoliage(avoid));
    foliageInitialized = true;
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
    const offsetRadius = ag.current_location === "Rektörlük Meclis Salonu" ? 9.2 : 4.5;
    const target = new THREE.Vector3(
      locVec.x + Math.cos(angle) * offsetRadius,
      0,
      locVec.z + Math.sin(angle) * offsetRadius
    );

    if (!agentMeshes.has(ag.name)) {
      const grp = new THREE.Group();
      const color = new THREE.Color(ag.color || "#38bdf8");

      const body = new THREE.Mesh(
        new THREE.CapsuleGeometry(0.42, 0.78, 6, 12),
        new THREE.MeshStandardMaterial({
          color,
          emissive: color,
          emissiveIntensity: 0.3,
          roughness: 0.35,
        })
      );
      body.position.y = 1.05;
      body.castShadow = true;
      grp.add(body);

      const visor = new THREE.Mesh(
        new THREE.SphereGeometry(0.26, 12, 10),
        new THREE.MeshBasicMaterial({ color: 0xffffff })
      );
      visor.position.set(0, 1.35, 0.3);
      grp.add(visor);

      const label = createLabelSprite(ag.name, ag.color || "#38bdf8");
      label.scale.set(4.1, 0.92, 1);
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

// --- Işık Profili Uygulayıcı ---
const btnLighting = document.getElementById("btn-lighting");

function applyLightingPreset(key) {
  const p = LIGHTING_PRESETS[key];
  scene.background = new THREE.Color(p.sky);
  scene.fog = new THREE.FogExp2(p.fog, p.fogDensity);
  hemiLight.color.setHex(p.hemiSky);
  hemiLight.groundColor.setHex(p.hemiGround);
  hemiLight.intensity = p.hemiIntensity;
  sunLight.color.setHex(p.sunColor);
  sunLight.intensity = p.sunIntensity;
  sunLight.position.set(...p.sunPos);
  lampHeadMat.emissiveIntensity = p.lampEmissive;
  coreGlow.intensity = p.coreIntensity;
  if (btnLighting) btnLighting.textContent = `Işık: ${p.label}`;
}
applyLightingPreset(PRESET_ORDER[currentPresetIdx]);

if (btnLighting) {
  btnLighting.addEventListener("click", () => {
    currentPresetIdx = (currentPresetIdx + 1) % PRESET_ORDER.length;
    applyLightingPreset(PRESET_ORDER[currentPresetIdx]);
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
    entry.group.position.y = Math.sin(t * 2.4 + entry.phase) * 0.11;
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
