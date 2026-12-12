/**
 * OMEGA System — Three.js 3B Yapay Zeka Külliyesi ve Tam İşlevli Komuta Merkezi
 * MacBook Air M1 optimizasyonu: InstancedMesh, 256px prosedürel çim, DPR <= 1.5, low-power WebGL.
 */

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("canvas-container");

const BUILDING_TO_AGENT = {
  "Rektörlük Meclis Salonu": "egabot-Forums",
  "Bilim Fakültesi": "egabot-Science",
  "Teknoloji Fakültesi": "egabot-Technologies",
  "Endüstri Atölyesi": "egabot-Industries",
  "Eğitim Enstitüsü": "egabot-Education",
  "Sosyal Koordinasyon Merkezi": "egabot-Social",
  "Kültür ve Kurgu Stüdyosu": "egabot-Entertainment",
  "Mimarlık Ofisi": "egabot-Building",
};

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
const camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.1, 300);
camera.position.set(0, 34, 48);

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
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

let cameraFocusTarget = null;

function focusCameraOn(x, z) {
  cameraFocusTarget = new THREE.Vector3(x, 0, z);
}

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

// --- 256x256 Prosedürel Çim Dokusu ---
function createGrassTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#2b4632";
  ctx.fillRect(0, 0, 256, 256);
  let seed = 42;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
  for (let i = 0; i < 1600; i++) {
    const x = rand() * 256;
    const y = rand() * 256;
    const r = 1 + rand() * 3.5;
    ctx.fillStyle = rand() > 0.5 ? "rgba(63, 104, 68, 0.28)" : "rgba(26, 46, 31, 0.25)";
    ctx.fillRect(x, y, r, r);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(14, 14);
  return tex;
}

// --- Doğal Kampüs Zemini, Meydan, Yansıtıcı Havuz ve Yollar ---
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(58, 56),
  new THREE.MeshStandardMaterial({ map: createGrassTexture(), roughness: 0.94, metalness: 0.02 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const stoneMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.85, metalness: 0.08 });
const plaza = new THREE.Mesh(new THREE.CylinderGeometry(11.4, 11.8, 0.16, 40), stoneMat);
plaza.position.y = 0.08;
plaza.receiveShadow = true;
scene.add(plaza);

const waterRing = new THREE.Mesh(
  new THREE.RingGeometry(6.3, 8.2, 48),
  new THREE.MeshStandardMaterial({ color: 0x1e4e68, roughness: 0.16, metalness: 0.55 })
);
waterRing.rotation.x = -Math.PI / 2;
waterRing.position.y = 0.17;
scene.add(waterRing);

const ringPath = new THREE.Mesh(
  new THREE.RingGeometry(13.6, 15.8, 56),
  new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.88 })
);
ringPath.rotation.x = -Math.PI / 2;
ringPath.position.y = 0.05;
ringPath.receiveShadow = true;
scene.add(ringPath);

const pathMat = new THREE.MeshStandardMaterial({ color: 0x3f4e63, roughness: 0.9 });
for (let i = 0; i < 4; i++) {
  const walkway = new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.06, 68), pathMat);
  walkway.position.y = 0.03;
  walkway.rotation.y = (i * Math.PI) / 4;
  walkway.receiveShadow = true;
  scene.add(walkway);
}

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
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x263244, roughness: 0.65, metalness: 0.25 });
  const trimGeo = new THREE.BoxGeometry(8.25, 0.16, 0.95);
  const trimMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0ea5e9, emissiveIntensity: 0.45 });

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

  const lampCount = 16;
  const poles = new THREE.InstancedMesh(
    new THREE.CylinderGeometry(0.08, 0.11, 2.5, 6),
    new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.5, roughness: 0.4 }),
    lampCount
  );
  const heads = new THREE.InstancedMesh(new THREE.SphereGeometry(0.22, 8, 8), lampHeadMat, lampCount);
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

function buildCampusFoliage(avoidPoints) {
  const isClear = (x, z, minDist) => {
    const r = Math.hypot(x, z);
    if (r < 11.8 || r > 40.5) return false;
    if (r > 13.0 && r < 16.8) return false;
    if (Math.abs(x) < 2.1 || Math.abs(z) < 2.1) return false;
    for (const pt of avoidPoints) {
      if (Math.hypot(x - pt.x, z - pt.z) < (pt.r || minDist)) return false;
    }
    return true;
  };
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
  const pines = treeSpots.filter((t) => t.type === "pine");
  const oaks = treeSpots.filter((t) => t.type === "oak");

  const trunksInst = new THREE.InstancedMesh(
    new THREE.CylinderGeometry(0.16, 0.26, 1.5, 6),
    new THREE.MeshStandardMaterial({ color: 0x5c4033, roughness: 0.92 }),
    treeSpots.length
  );
  const pinesInst = new THREE.InstancedMesh(
    new THREE.ConeGeometry(1.15, 3.2, 7),
    new THREE.MeshStandardMaterial({ color: 0x245536, roughness: 0.88 }),
    Math.max(1, pines.length)
  );
  const oaksInst = new THREE.InstancedMesh(
    new THREE.DodecahedronGeometry(1.25, 0),
    new THREE.MeshStandardMaterial({ color: 0x356e43, roughness: 0.86 }),
    Math.max(1, oaks.length)
  );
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

  const bushSpots = [];
  for (let tries = 0; tries < 250 && bushSpots.length < 28; tries++) {
    const a = rand() * Math.PI * 2;
    const r = 12.2 + rand() * 26.0;
    const x = Math.cos(a) * r;
    const z = Math.sin(a) * r;
    if (!isClear(x, z, 4.2)) continue;
    bushSpots.push({ x, z, s: 0.65 + rand() * 0.55 });
  }
  const bushesInst = new THREE.InstancedMesh(
    new THREE.IcosahedronGeometry(0.65, 0),
    new THREE.MeshStandardMaterial({ color: 0x3f7a4c, roughness: 0.9 }),
    Math.max(1, bushSpots.length)
  );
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
let latestState = null;

function createLabelSprite(text, color = "#e2e8f0") {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 56;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(7, 11, 17, 0.82)";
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
  while (group.children.length > 0) group.remove(group.children[0]);
}

function buildCampusStructures(buildings, parcels) {
  clearGroup(buildingsGroup);
  clearGroup(parcelsGroup);
  buildingLocations.clear();
  clickableObjects.length = 0;
  rotatingCoreRing = null;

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

  const concreteMat = new THREE.MeshStandardMaterial({ color: 0x2b3648, metalness: 0.22, roughness: 0.62 });
  const glassMat = new THREE.MeshStandardMaterial({ color: 0x16293d, metalness: 0.72, roughness: 0.18 });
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
      grp.add(base);
      const glassBand = new THREE.Mesh(new THREE.CylinderGeometry(4.95, 5.15, 1.4, 8), glassMat);
      glassBand.position.y = 2.5;
      grp.add(glassBand);
      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(3.6, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2),
        new THREE.MeshStandardMaterial({ color: 0x162032, emissive: accent, emissiveIntensity: 0.28, metalness: 0.55, roughness: 0.25 })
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
      const court = new THREE.Mesh(new THREE.BoxGeometry(7.8, 0.2, 7.8), plinthMat);
      court.position.y = 0.1;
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
        new THREE.MeshStandardMaterial({ color: 0x10b981, emissive: 0x059669, emissiveIntensity: 0.25, roughness: 0.35 })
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
      const deck = new THREE.Mesh(new THREE.CylinderGeometry(4.6, 4.8, 0.2, 12), plinthMat);
      deck.position.y = 0.1;
      grp.add(deck);
      const pavilion = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 3.4, 2.7, 8), glassMat);
      pavilion.position.y = 1.5;
      pavilion.castShadow = true;
      grp.add(pavilion);
      const roof = new THREE.Mesh(new THREE.ConeGeometry(3.8, 1.35, 8), accentMat);
      roof.position.y = 3.5;
      grp.add(roof);
      for (const offset of [[-3.4, 2.6], [3.4, 2.6]]) {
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
      const step = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.25, 4.8), plinthMat);
      step.position.y = 0.125;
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
        new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.3, roughness: 0.35 })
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

function gatherAgentsAtRectorate() {
  const entries = Array.from(agentMeshes.values());
  entries.forEach((entry, idx) => {
    const a = (idx / Math.max(1, entries.length)) * Math.PI * 2;
    entry.target.set(Math.cos(a) * 9.2, 0, Math.sin(a) * 9.2);
  });
  focusCameraOn(0, 0);
}

function disperseAgentsToSocialVenues() {
  const venues = ["Cami", "OMEGA Cafe", "OMEGA Restaurant"];
  const entries = Array.from(agentMeshes.values());
  entries.forEach((entry, idx) => {
    const venueName = venues[idx % venues.length];
    const loc = buildingLocations.get(venueName) || new THREE.Vector3(0, 0, 0);
    const a = idx * 1.4;
    entry.target.set(loc.x + Math.cos(a) * 4.8, 0, loc.z + Math.sin(a) * 4.8);
  });
}

// --- Işık ve Sesli Anons (0 Maliyet Web Speech API) ---
const btnLighting = document.getElementById("btn-lighting");
const btnVoice = document.getElementById("btn-voice");
let voiceEnabled = false;

function speakOverwatch(text) {
  if (!voiceEnabled || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text.slice(0, 180));
    utter.lang = "tr-TR";
    utter.rate = 0.96;
    utter.pitch = 0.82;
    window.speechSynthesis.speak(utter);
  } catch {
    // Sessizce geç
  }
}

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
  btnLighting.textContent = `Işık: ${p.label}`;
}
applyLightingPreset(PRESET_ORDER[currentPresetIdx]);

btnLighting.addEventListener("click", () => {
  currentPresetIdx = (currentPresetIdx + 1) % PRESET_ORDER.length;
  applyLightingPreset(PRESET_ORDER[currentPresetIdx]);
});

btnVoice.addEventListener("click", () => {
  voiceEnabled = !voiceEnabled;
  btnVoice.textContent = voiceEnabled ? "Ses: Açık" : "Ses: Kapalı";
  if (voiceEnabled) speakOverwatch("OMEGA Core sesli anons sistemi etkinleştirildi.");
});

// --- Animasyon Döngüsü ---
const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();
  if (rotatingCoreRing) rotatingCoreRing.rotation.z = t * 0.35;

  for (const entry of agentMeshes.values()) {
    entry.group.position.lerp(entry.target, 0.035);
    entry.group.position.y = Math.sin(t * 2.4 + entry.phase) * 0.11;
  }

  if (cameraFocusTarget) {
    controls.target.lerp(cameraFocusTarget, 0.08);
    if (controls.target.distanceTo(cameraFocusTarget) < 0.15) {
      cameraFocusTarget = null;
    }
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

// --- HUD Elemanları ve Sekme Kontrolü ---
const overwatchTextEl = document.getElementById("overwatch-text");
const telemetryEl = document.getElementById("model-telemetry");
const quotaPill = document.getElementById("quota-pill");
const parcelPill = document.getElementById("parcel-pill");
const wsPill = document.getElementById("ws-pill");
const agentListEl = document.getElementById("agent-list");
const agentCountLabel = document.getElementById("agent-count-label");
const councilLogsEl = document.getElementById("council-logs");
const socialLogsEl = document.getElementById("social-logs");
const telemetryBoxEl = document.getElementById("telemetry-box");
const taskListEl = document.getElementById("task-list");
const directAgentSelect = document.getElementById("direct-agent-select");
const taskAgentSelect = document.getElementById("task-agent-select");
const directInput = document.getElementById("direct-input");
const directOutputEl = document.getElementById("direct-output");
const pinRuleInput = document.getElementById("pin-rule-input");
const councilInput = document.getElementById("council-input");
const attachedFileChip = document.getElementById("attached-file-chip");
const attachedFileLabel = document.getElementById("attached-file-label");

let attachedFile = { name: "", excerpt: "" };

function setOverwatchText(text, announce = false) {
  overwatchTextEl.textContent = text;
  if (announce) speakOverwatch(text);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-pane").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

async function openDirectAgent(agentName) {
  switchTab("direct");
  if (directAgentSelect.querySelector(`option[value="${agentName}"]`)) {
    directAgentSelect.value = agentName;
  }
  const entry = agentMeshes.get(agentName);
  if (entry) focusCameraOn(entry.group.position.x, entry.group.position.z);

  try {
    const res = await fetch(`/api/egabots/${encodeURIComponent(agentName)}/memory`);
    const data = await res.json();
    const pinnedHtml = (data.pinned_rules || [])
      .map((r) => `<div style="color:#6ee7b7;font-size:10.5px;">${escapeHtml(r)}</div>`)
      .join("");
    setOverwatchText(`[${agentName} | Konum: ${data.egabot.current_location}]\n${data.recent_memory || data.egabot.domain}`);
    directOutputEl.innerHTML = `
      <div class="log-entry">
        <div class="log-meta"><span>${escapeHtml(agentName)} · 1:1 HAZIR</span><span>KATMAN 2</span></div>
        <div style="margin-bottom:4px;color:#cbd5e1;">${escapeHtml(data.egabot.domain)}</div>
        ${pinnedHtml}
      </div>`;
  } catch {
    setOverwatchText(`[${agentName}] 1:1 oturum hazır.`);
  }
}

// --- Raycasting (Bina & Egabot Tıklama) ---
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

renderer.domElement.addEventListener("pointerdown", (ev) => {
  pointer.x = (ev.clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(ev.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(clickableObjects, false);
  if (!hits.length) return;

  const { type, payload } = hits[0].object.userData || {};
  if (type === "building") {
    focusCameraOn(payload.pos_x, payload.pos_z);
    setOverwatchText(`[TESİS: ${payload.name}] ${payload.description} (İnşa: ${payload.built_by})`);
    const mappedAgent = BUILDING_TO_AGENT[payload.name];
    if (mappedAgent) openDirectAgent(mappedAgent);
  } else if (type === "egabot") {
    openDirectAgent(payload.name);
  }
});

// --- Sürükle-Bırak Dosya / PDF / Kod Okuyucu ---
const dropOverlay = document.getElementById("drop-overlay");
window.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropOverlay.classList.add("visible");
});
window.addEventListener("dragleave", (e) => {
  if (e.relatedTarget === null) dropOverlay.classList.remove("visible");
});
window.addEventListener("drop", async (e) => {
  e.preventDefault();
  dropOverlay.classList.remove("visible");
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  setOverwatchText(`Dosya çözümleniyor: ${file.name}...`);
  const reader = new FileReader();
  reader.onload = async () => {
    const b64 = String(reader.result).split(",")[1] || "";
    try {
      const res = await fetch("/api/extract-file", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: file.name, content_base64: b64 }),
      });
      const data = await res.json();
      attachedFile = { name: data.filename, excerpt: data.excerpt };
      attachedFileLabel.textContent = `${data.filename} (${data.chars_used} kar.)`;
      attachedFileChip.classList.add("visible");
      setOverwatchText(`Dosya bağlandı: ${data.filename} (${data.chars_used} karakter özeti hazır).`);
    } catch (err) {
      setOverwatchText(`Dosya okunamadı: ${err.message}`);
    }
  };
  reader.readAsDataURL(file);
});

document.getElementById("btn-clear-file").addEventListener("click", () => {
  attachedFile = { name: "", excerpt: "" };
  attachedFileChip.classList.remove("visible");
});

// --- HUD Çizimi ---
function renderHUD(state) {
  latestState = state;
  telemetryEl.textContent =
    `MODEL: ${state.llm.last_model_used} | ÇAĞRI: ${state.llm.total_api_calls} | TOKEN: ${state.llm.total_tokens_used} | YASAK: gemini-3.8-flash`;

  quotaPill.textContent = `EGABOT: ${state.active_count}/${state.max_egabots}`;
  parcelPill.textContent = `PARSEL: ${state.occupied_parcels}/${state.total_parcels}`;
  agentCountLabel.textContent = `${state.active_count} / ${state.max_egabots}`;

  const btnWsAuth = document.getElementById("btn-ws-auth");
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

  // Select listelerini koruyarak güncelle
  const prevDirect = directAgentSelect.value;
  const prevTaskAg = taskAgentSelect.value;
  const optionsHtml = state.egabots
    .map((a) => `<option value="${escapeHtml(a.name)}">${escapeHtml(a.name)}</option>`)
    .join("");
  directAgentSelect.innerHTML = optionsHtml;
  taskAgentSelect.innerHTML = `<option value="OMEGA-Core">OMEGA-Core</option>${optionsHtml}`;
  if (prevDirect) directAgentSelect.value = prevDirect;
  if (prevTaskAg) taskAgentSelect.value = prevTaskAg;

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
    el.addEventListener("click", () => openDirectAgent(el.dataset.agent));
  });

  // Meclis günlükleri (+ Görev Ekle + Workspace Doc/Taslak)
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
              `<div style="margin-top:3px;font-size:11px;color:#cbd5e1;"><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</div>`
          )
          .join("");
        const actions = log.council_response?.action_items || [];
        const actHtml = actions
          .slice(0, 4)
          .map(
            (item) => `
            <div class="action-row">
              <span>• ${escapeHtml(item)}</span>
              <button class="btn sm btn-add-action" data-title="${escapeHtml(item)}" data-log="${log.id}">+ Görev</button>
            </div>`
          )
          .join("");
        return `
          <div class="log-entry">
            <div class="log-meta">
              <span>#${log.id} · ${escapeHtml(log.model_used)} · ${log.tokens_used} tok</span>
              <span>
                <button class="btn sm btn-ws-export" data-log="${log.id}" data-mode="doc">Doc</button>
                <button class="btn sm btn-ws-export" data-log="${log.id}" data-mode="draft">Taslak</button>
              </span>
            </div>
            <div style="color:#fdba74;margin-bottom:4px;"><strong>Karar:</strong> ${escapeHtml(log.omega_verdict)}</div>
            <div style="font-size:10.5px;color:#94a3b8;"><strong>Forums:</strong> ${escapeHtml(log.forums_proposal)}</div>
            ${opHtml}
            ${actHtml}
          </div>`;
      })
      .join("");

    councilLogsEl.querySelectorAll(".btn-add-action").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await fetch("/api/tasks", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: btn.dataset.title,
            assigned_egabot: "OMEGA-Core",
            source_council_id: Number(btn.dataset.log),
          }),
        });
        setOverwatchText(`Görev panosuna eklendi: ${btn.dataset.title}`);
        await refreshState();
        switchTab("tasks");
      });
    });

    councilLogsEl.querySelectorAll(".btn-ws-export").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await fetch("/api/workspace/export", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ log_id: Number(btn.dataset.log), mode: btn.dataset.mode }),
        });
        const data = await res.json();
        setOverwatchText(data.message || "Workspace aktarımı tamamlandı.");
      });
    });
  }

  // Görevler
  const tasks = state.tasks || [];
  if (!tasks.length) {
    taskListEl.innerHTML =
      '<div class="log-entry">Henüz görev yok. Yukarıdan ekle veya Meclis kararlarındaki "+ Görev" düğmesine tıkla.</div>';
  } else {
    taskListEl.innerHTML = tasks
      .map(
        (t) => `
        <div class="task-row ${t.status === "done" ? "done" : ""}">
          <label style="display:flex;align-items:center;gap:7px;cursor:pointer;flex:1;">
            <input type="checkbox" class="task-toggle" data-id="${t.id}" ${t.status === "done" ? "checked" : ""} />
            <span>
              <strong>${escapeHtml(t.title)}</strong>
              <div style="font-size:10px;color:#94a3b8;">${escapeHtml(t.assigned_egabot)}</div>
            </span>
          </label>
          <button class="btn sm task-del" data-id="${t.id}">Sil</button>
        </div>`
      )
      .join("");

    taskListEl.querySelectorAll(".task-toggle").forEach((cb) => {
      cb.addEventListener("change", async () => {
        await fetch(`/api/tasks/${cb.dataset.id}/toggle`, { method: "POST" });
        await refreshState();
      });
    });
    taskListEl.querySelectorAll(".task-del").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await fetch(`/api/tasks/${btn.dataset.id}`, { method: "DELETE" });
        await refreshState();
      });
    });
  }

  // Sosyal yaşam
  if (!state.social_chats.length) {
    socialLogsEl.innerHTML = '<div class="log-entry">Sosyal mekanlarda henüz kayıt yok.</div>';
  } else {
    socialLogsEl.innerHTML = state.social_chats
      .map(
        (chat) => `
        <div class="log-entry">
          <div class="log-meta"><span>${escapeHtml(chat.venue)}</span><span>${escapeHtml((chat.participants || []).join(" & "))}</span></div>
          <div>${escapeHtml(chat.dialogue)}</div>
        </div>`
      )
      .join("");
  }

  // Günlük model telemetri tablosu
  const tel = state.telemetry || [];
  if (!tel.length) {
    telemetryBoxEl.innerHTML = '<div class="log-entry">Bugün henüz uzak API çağrısı yapılmadı.</div>';
  } else {
    telemetryBoxEl.innerHTML = `
      <table class="telemetry-table">
        <thead><tr><th>Model</th><th>OK</th><th>429/Hata</th><th>Tok</th></tr></thead>
        <tbody>
          ${tel
            .map(
              (r) =>
                `<tr><td>${escapeHtml(r.model_used)}</td><td style="color:#6ee7b7">${r.ok_calls}</td><td style="color:#fb7185">${r.fallback_errors}</td><td>${r.tokens}</td></tr>`
            )
            .join("")}
        </tbody>
      </table>`;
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

// --- API Aksiyonları ---
const btnSendCouncil = document.getElementById("btn-send-council");
btnSendCouncil.addEventListener("click", async () => {
  const rawPrompt = councilInput.value.trim();
  if (!rawPrompt) return;
  const finalPrompt = attachedFile.excerpt
    ? `${rawPrompt}\n\n[Ek Dosya: ${attachedFile.name}]\n${attachedFile.excerpt}`
    : rawPrompt;

  btnSendCouncil.disabled = true;
  gatherAgentsAtRectorate();
  setOverwatchText("egabot-Forums önerge hazırlıyor, tüm birimler Rektörlük Meydanı'nda toplanıyor...");
  try {
    const res = await fetch("/api/council", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: finalPrompt }),
    });
    const data = await res.json();
    let msg = data.omega_verdict || "Meclis oturumu tamamlandı.";
    if (data.spawn_report?.created) msg += ` | YENİ ALT EGABOT: ${data.spawn_report.egabot.name}`;
    if (data.building_report?.constructed) msg += ` | YENİ BİNA: ${data.building_report.building.name}`;
    setOverwatchText(msg, true);
    councilInput.value = "";
    await refreshState();
    switchTab("council");
    setTimeout(disperseAgentsToSocialVenues, 6500);
  } catch (err) {
    setOverwatchText(`Hata: ${err.message}`);
  } finally {
    btnSendCouncil.disabled = false;
  }
});

// 1:1 Uzman Sohbeti
const btnSendDirect = document.getElementById("btn-send-direct");
btnSendDirect.addEventListener("click", async () => {
  const agentName = directAgentSelect.value;
  const message = directInput.value.trim();
  if (!agentName || !message) return;

  btnSendDirect.disabled = true;
  setOverwatchText(`${agentName} ile 1:1 uzman oturumu yürütülüyor (Katman 2)...`);
  try {
    const res = await fetch("/api/direct-chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        egabot_name: agentName,
        message,
        file_name: attachedFile.name,
        file_excerpt: attachedFile.excerpt,
      }),
    });
    const data = await res.json();
    const fileBox = data.suggested_file
      ? `
        <div style="margin-top:8px;">
          <div class="log-meta">
            <span>ÖNERİLEN DOSYA: ${escapeHtml(data.suggested_file.filename)}</span>
            <button id="btn-approve-export" class="btn sm emerald">Onayla &amp; Kaydet (exports/)</button>
          </div>
          <pre class="code-preview">${escapeHtml(data.suggested_file.content)}</pre>
        </div>`
      : "";
    directOutputEl.innerHTML =
      `<div class="log-entry">
        <div class="log-meta"><span>${escapeHtml(agentName)}</span><span>${escapeHtml(data.model_used)} · ${data.tokens_used} tok</span></div>
        <div style="white-space:pre-wrap;">${escapeHtml(data.reply)}</div>
        ${fileBox}
      </div>` + directOutputEl.innerHTML;

    if (data.suggested_file) {
      const btnExport = document.getElementById("btn-approve-export");
      btnExport?.addEventListener("click", async () => {
        const expRes = await fetch("/api/export-file", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data.suggested_file),
        });
        const expData = await expRes.json();
        setOverwatchText(`Dosya onaylandı ve kaydedildi: ${expData.path}`);
        btnExport.disabled = true;
        btnExport.textContent = "Kaydedildi ✓";
      });
    }
    directInput.value = "";
    await refreshState();
  } catch (err) {
    setOverwatchText(`1:1 Hata: ${err.message}`);
  } finally {
    btnSendDirect.disabled = false;
  }
});

// Sabit Kural ([PINNED])
document.getElementById("btn-pin-rule").addEventListener("click", async () => {
  const agentName = directAgentSelect.value;
  const rule = pinRuleInput.value.trim();
  if (!agentName || !rule) return;
  const res = await fetch(`/api/egabots/${encodeURIComponent(agentName)}/pin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rule }),
  });
  const data = await res.json();
  if (data.ok) {
    pinRuleInput.value = "";
    setOverwatchText(`${agentName} için kalıcı kural sabitlendi.`);
    openDirectAgent(agentName);
  }
});

// Görev Ekleme
document.getElementById("btn-add-task").addEventListener("click", async () => {
  const title = document.getElementById("task-title-input").value.trim();
  if (!title) return;
  await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, assigned_egabot: taskAgentSelect.value }),
  });
  document.getElementById("task-title-input").value = "";
  await refreshState();
});

// Catch-Up, Workspace Auth, Brifing & Sosyal Mekanlar
document.getElementById("btn-catchup").addEventListener("click", async (e) => {
  const btn = e.currentTarget;
  btn.disabled = true;
  setOverwatchText("Uyuyan Külliye Catch-Up motoru çalıştırılıyor...");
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
    btn.disabled = false;
  }
});

document.getElementById("btn-ws-auth").addEventListener("click", async (e) => {
  const btn = e.currentTarget;
  btn.disabled = true;
  const res = await fetch("/api/workspace/auth", { method: "POST" });
  const data = await res.json();
  setOverwatchText(data.message || "Workspace güncellendi.");
  await refreshState();
  btn.disabled = false;
});

document.getElementById("btn-ws-briefing").addEventListener("click", async (e) => {
  const btn = e.currentTarget;
  btn.disabled = true;
  const res = await fetch("/api/workspace/briefing", { method: "POST" });
  const data = await res.json();
  setOverwatchText(data.ok ? `HAFTALIK BRİFİNG:\n${data.briefing}` : data.message);
  btn.disabled = false;
});

document.querySelectorAll(".venue-bar .btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const venue = btn.dataset.venue;
    btn.disabled = true;
    const loc = buildingLocations.get(venue);
    if (loc) focusCameraOn(loc.x, loc.z);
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

// --- Cmd+K Komut Paleti ---
const cmdkModal = document.getElementById("cmdk-modal");
const cmdkInput = document.getElementById("cmdk-input");
const cmdkResults = document.getElementById("cmdk-results");

function openCmdK() {
  cmdkModal.classList.add("visible");
  cmdkInput.value = "";
  cmdkInput.focus();
  renderCmdK("");
}
function closeCmdK() {
  cmdkModal.classList.remove("visible");
}

document.getElementById("btn-cmdk").addEventListener("click", openCmdK);
cmdkModal.addEventListener("click", (e) => {
  if (e.target === cmdkModal) closeCmdK();
});

window.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    cmdkModal.classList.contains("visible") ? closeCmdK() : openCmdK();
  } else if (e.key === "Escape") {
    closeCmdK();
  }
});

async function renderCmdK(query) {
  const res = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
  const data = await res.json();
  const items = [];

  items.push({
    label: "Işık Modunu Değiştir (Gündüz / Gün Batımı / Gece)",
    tag: "KOMUT",
    action: () => btnLighting.click(),
  });
  items.push({
    label: "Rektörlük Meydanı'nda Toplan (3B Animasyon)",
    tag: "KOMUT",
    action: () => gatherAgentsAtRectorate(),
  });
  items.push({
    label: "Egabot'ları Sosyal Mekanlara Dağıt",
    tag: "KOMUT",
    action: () => disperseAgentsToSocialVenues(),
  });

  (data.buildings || []).forEach((b) => {
    items.push({
      label: b.name,
      tag: "BİNA",
      action: () => {
        focusCameraOn(b.pos_x, b.pos_z);
        setOverwatchText(`[TESİS: ${b.name}] ${b.description}`);
      },
    });
  });

  (data.egabots || []).forEach((a) => {
    items.push({
      label: `${a.name} — 1:1 Uzman Oturumu`,
      tag: "EGABOT",
      action: () => openDirectAgent(a.name),
    });
  });

  (data.memories || []).forEach((m) => {
    items.push({
      label: `${m.egabot}: ${m.snippet.slice(0, 75)}`,
      tag: "HAFIZA",
      action: () => {
        setOverwatchText(`[HAFIZA | ${m.egabot}] ${m.snippet}`);
        openDirectAgent(m.egabot);
      },
    });
  });

  cmdkResults.innerHTML = items
    .map(
      (it, idx) =>
        `<div class="cmdk-item" data-idx="${idx}"><span>${escapeHtml(it.label)}</span><span class="cmdk-tag">${it.tag}</span></div>`
    )
    .join("");
  cmdkResults.querySelectorAll(".cmdk-item").forEach((el) => {
    el.addEventListener("click", () => {
      items[Number(el.dataset.idx)].action();
      closeCmdK();
    });
  });
}

cmdkInput.addEventListener("input", () => renderCmdK(cmdkInput.value));

refreshState();
