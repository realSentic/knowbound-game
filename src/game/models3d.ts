import type { Hero } from './heroes';
import * as THREE from 'three';
import {
  ARENA_WORLD_D,
  ARENA_WORLD_W,
  DOOR_HALF_WORLD,
  DOOR_WORLD_X,
  DOOR_WORLD_Z,
  ROOM_PALETTES_3D,
  WALL_PAD_WORLD,
} from './world3dMath';
import { RoomType } from './types';

const INK_HEX = 0x090514;
const YELLOW_HEX = 0xfde047;
const GOLD_HEX = 0xfacc15;

export function createContactShadowTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext('2d')!;
  const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 60);
  grad.addColorStop(0, 'rgba(9, 5, 20, 0.72)');
  grad.addColorStop(0.6, 'rgba(9, 5, 20, 0.34)');
  grad.addColorStop(1, 'rgba(9, 5, 20, 0.0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createFloorCheckerTexture(
  tileA: string,
  tileB: string,
  maxAnisotropy: number
): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d')!;
  const cell = 128;
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 4; x++) {
      ctx.fillStyle = (x + y) % 2 === 0 ? tileA : tileB;
      ctx.fillRect(x * cell, y * cell, cell, cell);
      // Bold cartoon tile grout & subtle stone grain
      ctx.strokeStyle = 'rgba(9, 5, 20, 0.55)';
      ctx.lineWidth = 6;
      ctx.strokeRect(x * cell + 3, y * cell + 3, cell - 6, cell - 6);
      ctx.fillStyle = 'rgba(255, 255, 255, 0.05)';
      ctx.fillRect(x * cell + 12, y * cell + 12, cell - 24, 10);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(5, 3.2);
  tex.anisotropy = maxAnisotropy;
  return tex;
}

export function createStoneBumpTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = '#808080';
  ctx.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 420; i++) {
    const v = 96 + Math.floor(Math.random() * 64);
    ctx.fillStyle = `rgb(${v},${v},${v})`;
    ctx.fillRect(Math.random() * 256, Math.random() * 256, 6 + Math.random() * 14, 4 + Math.random() * 10);
  }
  ctx.strokeStyle = '#303030';
  ctx.lineWidth = 4;
  for (let p = 0; p < 256; p += 64) {
    ctx.beginPath();
    ctx.moveTo(p, 0);
    ctx.lineTo(p, 256);
    ctx.moveTo(0, p);
    ctx.lineTo(256, p);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.NoColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(5, 3.2);
  return tex;
}

interface BillboardLabelOptions {
  bg?: string;
  border?: string;
  textColor?: string;
  subtext?: string;
  fitText?: boolean;
  multiline?: boolean;
}

export function createLabelBillboardTexture(
  text: string,
  opts: BillboardLabelOptions = {}
): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = opts.multiline ? 256 : 144;
  const ctx = canvas.getContext('2d')!;
  const bg = opts.bg ?? '#3b0764';
  const border = opts.border ?? '#090514';
  const textColor = opts.textColor ?? '#fde047';

  ctx.clearRect(0, 0, 512, 144);

  // Comic drop shadow
  ctx.fillStyle = '#090514';
  ctx.beginPath();
  ctx.roundRect(18, 18, 480, canvas.height - 34, 22);
  ctx.fill();

  // Main badge
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(10, 10, 480, canvas.height - 34, 22);
  ctx.fill();
  ctx.lineWidth = 10;
  ctx.strokeStyle = border;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  const trimmed = !opts.fitText && text.length > 26 ? `${text.slice(0, 24)}…` : text;
  const fontSize = trimmed.length > 18 ? 34 : 42;
  ctx.font = `900 ${fontSize}px "Fredoka", "Nunito", sans-serif`;
  ctx.lineWidth = 9;
  ctx.strokeStyle = '#090514';
  const yPos = opts.subtext ? 54 : 66;
  ctx.fillStyle = textColor;
  if (opts.multiline) {
    const words = text.trim().split(/\s+/);
    for (let size = 52; size >= 16; size -= 2) {
      ctx.font = `900 ${size}px "Fredoka", "Nunito", sans-serif`;
      const lines: string[] = [];
      let line = '';
      for (const word of words) {
        const candidate = line ? line + ' ' + word : word;
        if (line && ctx.measureText(candidate).width > 438) {
          lines.push(line);
          line = word;
        } else {
          line = candidate;
        }
      }
      lines.push(line);
      const spacing = size * 1.18;
      if (spacing * lines.length > 200) continue;
      ctx.lineWidth = size * 0.18;
      lines.forEach((value, i) => {
        const y = 122 + (i - (lines.length - 1) / 2) * spacing;
        ctx.strokeText(value, 250, y, 438);
        ctx.fillText(value, 250, y, 438);
      });
      break;
    }
  } else {
    ctx.strokeText(trimmed, 250, yPos, 438);
    ctx.fillText(trimmed, 250, yPos, 438);
  }

  if (opts.subtext) {
    ctx.font = '800 22px "Nunito", sans-serif';
    ctx.lineWidth = 6;
    ctx.strokeText(opts.subtext, 250, 96);
    ctx.fillStyle = '#ffffff';
    ctx.fillText(opts.subtext, 250, 96);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createBillboardLabel(
  text: string,
  scaleX = 3.25,
  scaleY = 0.92,
  opts: BillboardLabelOptions = {}
): THREE.Sprite {
  const tex = createLabelBillboardTexture(text, opts);
  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthTest: true,
    depthWrite: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(scaleX, scaleY, 1);
  return sprite;
}

export function updateBillboardLabel(
  sprite: THREE.Sprite,
  text: string,
  opts: BillboardLabelOptions = {}
): void {
  const mat = sprite.material as THREE.SpriteMaterial;
  if (mat.map) mat.map.dispose();
  mat.map = createLabelBillboardTexture(text, opts);
  mat.needsUpdate = true;
}

function addOutlineEdges(mesh: THREE.Mesh, colorHex = INK_HEX, threshold = 22): void {
  const edges = new THREE.EdgesGeometry(mesh.geometry, threshold);
  const line = new THREE.LineSegments(
    edges,
    new THREE.LineBasicMaterial({ color: colorHex, transparent: true, opacity: 0.9 })
  );
  mesh.add(line);
}

export interface DungeonShell3D {
  group: THREE.Group;
  floorMesh: THREE.Mesh;
  floorMat: THREE.MeshStandardMaterial;
  wallMat: THREE.MeshStandardMaterial;
  accentRingMesh: THREE.Mesh;
  accentRingMat: THREE.MeshStandardMaterial;
  doorBarrierMesh: THREE.Mesh;
  doorBarrierMat: THREE.MeshStandardMaterial;
  doorPortalMesh: THREE.Mesh;
  torchFlames: THREE.Mesh[];
  applyRoomTheme: (roomType: RoomType, maxAnisotropy: number) => void;
  updateDoorVisual: (roomCleared: boolean, elapsed: number, beatPhase: number) => void;
}

export function createDungeonShell3D(
  bumpTex: THREE.CanvasTexture,
  maxAnisotropy: number
): DungeonShell3D {
  const group = new THREE.Group();

  const floorW = ARENA_WORLD_W - WALL_PAD_WORLD * 2;
  const floorD = ARENA_WORLD_D - WALL_PAD_WORLD * 2;

  const floorTex = createFloorCheckerTexture(
    ROOM_PALETTES_3D.monster_arena.tileA,
    ROOM_PALETTES_3D.monster_arena.tileB,
    maxAnisotropy
  );

  const floorMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    map: floorTex,
    bumpMap: bumpTex,
    bumpScale: 0.08,
    roughness: 0.72,
    metalness: 0.08,
  });

  // Main playable stone floor (surface at y = 0)
  const floorGeo = new THREE.BoxGeometry(floorW + 0.6, 0.4, floorD + 0.6);
  const floorMesh = new THREE.Mesh(floorGeo, floorMat);
  floorMesh.position.set(0, -0.2, 0);
  floorMesh.receiveShadow = true;
  group.add(floorMesh);

  // Outer carved dark-purple courtyard apron extending beyond walls
  const apronMat = new THREE.MeshStandardMaterial({
    color: 0x1a0633,
    roughness: 0.92,
    metalness: 0.05,
  });
  const apron = new THREE.Mesh(new THREE.BoxGeometry(64, 0.5, 48), apronMat);
  apron.position.set(0, -0.35, 0);
  apron.receiveShadow = true;
  group.add(apron);

  // Glowing center FNF beat stage ring (offset +0.025 on Y to prevent Z-fighting)
  const accentRingMat = new THREE.MeshStandardMaterial({
    color: 0xec4899,
    emissive: 0xec4899,
    emissiveIntensity: 0.7,
    roughness: 0.35,
    metalness: 0.2,
    transparent: true,
    opacity: 0.55,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
  });
  const accentRingMesh = new THREE.Mesh(
    new THREE.RingGeometry(4.1, 4.45, 48),
    accentRingMat
  );
  accentRingMesh.rotation.x = -Math.PI / 2;
  accentRingMesh.position.set(0, 0.025, 0.3);
  group.add(accentRingMesh);

  // Comic-outlined perimeter stone walls
  const wallMat = new THREE.MeshStandardMaterial({
    color: 0x2e1065,
    bumpMap: bumpTex,
    bumpScale: 0.12,
    roughness: 0.85,
    metalness: 0.1,
  });
  const trimMat = new THREE.MeshStandardMaterial({
    color: GOLD_HEX,
    roughness: 0.35,
    metalness: 0.65,
  });
  const wallH = 2.7;
  const wallThick = 1.1;
  const halfW = floorW * 0.5;
  const halfD = floorD * 0.5;

  const makeWallSegment = (
    w: number,
    h: number,
    d: number,
    x: number,
    z: number,
    withGoldCap = true
  ) => {
    const seg = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), wallMat);
    body.position.set(0, h * 0.5, 0);
    body.castShadow = true;
    body.receiveShadow = true;
    addOutlineEdges(body);
    seg.add(body);

    if (withGoldCap) {
      const cap = new THREE.Mesh(new THREE.BoxGeometry(w + 0.12, 0.24, d + 0.12), trimMat);
      cap.position.set(0, h + 0.12, 0);
      addOutlineEdges(cap);
      seg.add(cap);
    }

    seg.position.set(x, 0, z);
    group.add(seg);
  };

  // Low South parapet wall so third-person camera & bottom HUD hints stay 100% clear
  makeWallSegment(floorW + wallThick * 2, 0.55, wallThick, 0, halfD + wallThick * 0.5, false);
  // West and East full height walls
  makeWallSegment(wallThick, wallH, floorD + wallThick * 2, -halfW - wallThick * 0.5, 0);
  makeWallSegment(wallThick, wallH, floorD + wallThick * 2, halfW + wallThick * 0.5, 0);

  // North wall split around framed Doorway
  const doorGapHalf = DOOR_HALF_WORLD + 0.15;
  const northWingW = halfW - doorGapHalf;
  makeWallSegment(
    northWingW + wallThick,
    wallH,
    wallThick,
    -(doorGapHalf + northWingW * 0.5 + wallThick * 0.5) + wallThick * 0.5,
    -halfD - wallThick * 0.5
  );
  makeWallSegment(
    northWingW + wallThick,
    wallH,
    wallThick,
    doorGapHalf + northWingW * 0.5,
    -halfD - wallThick * 0.5
  );

  // North Door Archway Jambs & Lintel
  const jambMat = new THREE.MeshStandardMaterial({
    color: 0x4c1d95,
    roughness: 0.45,
    metalness: 0.45,
  });
  for (const side of [-1, 1]) {
    const jamb = new THREE.Mesh(new THREE.BoxGeometry(0.65, 3.3, 1.35), jambMat);
    jamb.position.set(DOOR_WORLD_X + side * (doorGapHalf + 0.25), 1.65, DOOR_WORLD_Z - 0.3);
    jamb.castShadow = true;
    addOutlineEdges(jamb);
    group.add(jamb);
  }
  const lintel = new THREE.Mesh(new THREE.BoxGeometry(doorGapHalf * 2 + 1.2, 0.72, 1.45), trimMat);
  lintel.position.set(DOOR_WORLD_X, 3.45, DOOR_WORLD_Z - 0.3);
  addOutlineEdges(lintel);
  group.add(lintel);

  const doorSign = createBillboardLabel('EXIT DOOR', 2.2, 0.58, {
    bg: '#4c1d95',
    textColor: '#fde047',
  });
  doorSign.position.set(DOOR_WORLD_X, 4.35, DOOR_WORLD_Z - 0.2);
  group.add(doorSign);

  // Door Barrier / Portal energy field
  const doorBarrierMat = new THREE.MeshStandardMaterial({
    color: 0xec4899,
    emissive: 0xec4899,
    emissiveIntensity: 0.85,
    roughness: 0.2,
    transparent: true,
    opacity: 0.72,
  });
  const doorBarrierMesh = new THREE.Mesh(
    new THREE.BoxGeometry(doorGapHalf * 2, 2.9, 0.22),
    doorBarrierMat
  );
  doorBarrierMesh.position.set(DOOR_WORLD_X, 1.45, DOOR_WORLD_Z - 0.25);
  group.add(doorBarrierMesh);

  const doorPortalMesh = new THREE.Mesh(
    new THREE.TorusGeometry(1.15, 0.16, 12, 32),
    new THREE.MeshStandardMaterial({
      color: 0x22d3ee,
      emissive: 0x22d3ee,
      emissiveIntensity: 1.2,
      roughness: 0.2,
    })
  );
  doorPortalMesh.position.set(DOOR_WORLD_X, 1.55, DOOR_WORLD_Z - 0.25);
  doorPortalMesh.visible = false;
  group.add(doorPortalMesh);

  // 4 Corner Stone Pillars + Glowing Torch Sconces
  const torchFlames: THREE.Mesh[] = [];
  const flameGeo = new THREE.ConeGeometry(0.28, 0.65, 8);
  const flameMat = new THREE.MeshStandardMaterial({
    color: YELLOW_HEX,
    emissive: 0xf59e0b,
    emissiveIntensity: 1.4,
    roughness: 0.3,
  });
  const pillarGeo = new THREE.CylinderGeometry(0.62, 0.76, 3.8, 8);
  const corners: [number, number][] = [
    [-halfW + 0.25, -halfD + 0.25],
    [halfW - 0.25, -halfD + 0.25],
    [-halfW + 0.25, halfD - 0.25],
    [halfW - 0.25, halfD - 0.25],
  ];

  for (const [cx, cz] of corners) {
    const pGroup = new THREE.Group();
    const shaft = new THREE.Mesh(pillarGeo, jambMat);
    shaft.position.y = 1.9;
    shaft.castShadow = true;
    shaft.receiveShadow = true;
    addOutlineEdges(shaft);
    pGroup.add(shaft);

    const cap = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.36, 1.5), trimMat);
    cap.position.y = 3.92;
    addOutlineEdges(cap);
    pGroup.add(cap);

    const brazier = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.25, 0.35, 8), trimMat);
    brazier.position.y = 4.25;
    pGroup.add(brazier);

    const flame = new THREE.Mesh(flameGeo, flameMat);
    flame.position.y = 4.65;
    pGroup.add(flame);
    torchFlames.push(flame);

    pGroup.position.set(cx, 0, cz);
    group.add(pGroup);
  }

  // Soft warm sconce PointLights (capped at 2 unshadowed lights for budget)
  const northTorchLight = new THREE.PointLight(0xfacc15, 18, 22, 1.7);
  northTorchLight.position.set(0, 5.2, -halfD + 1.5);
  group.add(northTorchLight);

  const southTorchLight = new THREE.PointLight(0xd946ef, 14, 24, 1.7);
  southTorchLight.position.set(0, 5.2, halfD - 1.5);
  group.add(southTorchLight);

  const applyRoomTheme = (roomType: RoomType, maxAniso: number) => {
    const pal = ROOM_PALETTES_3D[roomType];
    if (floorMat.map) floorMat.map.dispose();
    floorMat.map = createFloorCheckerTexture(pal.tileA, pal.tileB, maxAniso);
    floorMat.needsUpdate = true;
    wallMat.color.setHex(pal.wallHex);
    accentRingMat.color.setHex(pal.accentHex);
    accentRingMat.emissive.setHex(pal.accentHex);
  };

  const updateDoorVisual = (roomCleared: boolean, elapsed: number, beatPhase: number) => {
    const pulse = 1 + Math.sin(beatPhase * Math.PI * 2) * 0.04;
    accentRingMesh.scale.set(pulse, pulse, 1);

    for (let i = 0; i < torchFlames.length; i++) {
      const f = torchFlames[i];
      const wobble = 0.88 + Math.sin(elapsed * 8 + i * 1.7) * 0.16;
      f.scale.set(1, wobble, 1);
      f.rotation.y = elapsed * 2 + i;
    }

    if (roomCleared) {
      doorBarrierMesh.visible = false;
      doorPortalMesh.visible = true;
      doorPortalMesh.rotation.z = elapsed * 2.5;
      const pScale = 1 + Math.sin(elapsed * 5) * 0.08;
      doorPortalMesh.scale.setScalar(pScale);
    } else {
      doorBarrierMesh.visible = true;
      doorPortalMesh.visible = false;
      doorBarrierMat.opacity = 0.58 + Math.sin(elapsed * 4) * 0.16;
    }
  };

  return {
    group,
    floorMesh,
    floorMat,
    wallMat,
    accentRingMesh,
    accentRingMat,
    doorBarrierMesh,
    doorBarrierMat,
    doorPortalMesh,
    torchFlames,
    applyRoomTheme,
    updateDoorVisual,
  };
}

export interface PlayerModel3D {
  root: THREE.Group;
  bodyGroup: THREE.Group;
  leftLeg: THREE.Mesh;
  rightLeg: THREE.Mesh;
  weaponArm: THREE.Group;
  swordMesh: THREE.Group;
  bowMesh: THREE.Group;
  slashArcMesh: THREE.Mesh;
  carriedOrbMesh: THREE.Mesh;
  shadowDisc: THREE.Mesh;
  bodyMat: THREE.MeshStandardMaterial;
  capMat: THREE.MeshStandardMaterial;
  setHeroAppearance: (hero: Hero) => void;
  sync: (opts: {
    x: number;
    z: number;
    aimAngle: number;
    walkDist: number;
    slashTimer: number;
    hurtFlash: number;
    invulnTimer: number;
    carryingOrb: boolean;
    squashX: number;
    squashY: number;
    beatPhase: number;
    useBow: boolean;
  }) => void;
}

export function createPlayerModel3D(shadowTex: THREE.CanvasTexture): PlayerModel3D {
  const root = new THREE.Group();

  // Contact shadow grounded at y=0.015
  const shadowDisc = new THREE.Mesh(
    new THREE.CircleGeometry(0.85, 24),
    new THREE.MeshBasicMaterial({
      map: shadowTex,
      transparent: true,
      opacity: 0.45,
      depthWrite: false,
    })
  );
  shadowDisc.rotation.x = -Math.PI / 2;
  shadowDisc.position.y = 0.015;
  root.add(shadowDisc);

  const bodyGroup = new THREE.Group();
  root.add(bodyGroup);

  const inkMat = new THREE.MeshStandardMaterial({ color: INK_HEX, roughness: 0.85, metalness: 0.05 });
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x7e22ce, roughness: 0.55, metalness: 0.15 });
  const skinMat = new THREE.MeshStandardMaterial({ color: 0xfde68a, roughness: 0.65, metalness: 0.02 });
  const capMat = new THREE.MeshStandardMaterial({ color: 0x22d3ee, roughness: 0.32, metalness: 0.15 });
  const goldMat = new THREE.MeshStandardMaterial({ color: GOLD_HEX, roughness: 0.25, metalness: 0.78 });

  // Boots / Legs
  const bootGeo = new THREE.BoxGeometry(0.32, 0.42, 0.42);
  const leftLeg = new THREE.Mesh(bootGeo, inkMat);
  leftLeg.position.set(-0.26, 0.21, 0);
  leftLeg.castShadow = true;
  addOutlineEdges(leftLeg, GOLD_HEX);
  bodyGroup.add(leftLeg);

  const rightLeg = new THREE.Mesh(bootGeo, inkMat);
  rightLeg.position.set(0.26, 0.21, 0);
  rightLeg.castShadow = true;
  addOutlineEdges(rightLeg, GOLD_HEX);
  bodyGroup.add(rightLeg);

  // Armored Purple Tunic Torso
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.56, 0.88, 12), bodyMat);
  torso.position.set(0, 0.86, 0);
  torso.castShadow = true;
  addOutlineEdges(torso);
  bodyGroup.add(torso);

  // Golden Belt + Buckle
  const belt = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.55, 0.16, 12), goldMat);
  belt.position.set(0, 0.58, 0);
  bodyGroup.add(belt);

  // Extruded Cape on Back (+Z is behind when facing -Z? Wait: sim aimAngle=0 is +X, aimAngle=-PI/2 is -Z North)
  // We align model forward along +X in local space so rotation.y = -aimAngle works cleanly!
  const capeShape = new THREE.Shape();
  capeShape.moveTo(-0.35, 0);
  capeShape.lineTo(0.35, 0);
  capeShape.lineTo(0.46, -0.78);
  capeShape.lineTo(-0.46, -0.78);
  capeShape.closePath();
  const capeGeo = new THREE.ExtrudeGeometry(capeShape, {
    depth: 0.08,
    bevelEnabled: true,
    bevelSize: 0.02,
    bevelThickness: 0.02,
    bevelSegments: 2,
  });
  const cape = new THREE.Mesh(capeGeo, new THREE.MeshStandardMaterial({ color: 0xec4899, roughness: 0.6 }));
  cape.rotation.y = -Math.PI / 2;
  cape.rotation.z = 0.18;
  cape.position.set(-0.42, 1.24, 0);
  cape.castShadow = true;
  bodyGroup.add(cape);

  // Head + FNF Backwards Cyan Cap + Glowing Eyes (facing +X in local model space)
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.44, 16, 14), skinMat);
  head.position.set(0, 1.62, 0);
  head.castShadow = true;
  bodyGroup.add(head);

  const capDome = new THREE.Mesh(
    new THREE.SphereGeometry(0.46, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.56),
    capMat
  );
  capDome.position.set(0, 1.66, 0);
  bodyGroup.add(capDome);

  // Cap visor pointing backward (-X)
  const capBrim = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.09, 0.52), capMat);
  capBrim.position.set(-0.34, 1.72, 0);
  addOutlineEdges(capBrim);
  bodyGroup.add(capBrim);

  // Reuse the animated body, with class-specific silhouettes on the same rig.
  const hood = new THREE.Mesh(new THREE.SphereGeometry(0.49, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.55), bodyMat);
  hood.position.set(-0.045, 1.72, 0);
  hood.scale.set(1.02, 1.18, 1);
  const pauldrons = new THREE.Group();
  for (const side of [-1, 1]) {
    const pauldron = new THREE.Mesh(new THREE.DodecahedronGeometry(0.31), goldMat);
    pauldron.position.set(0, 1.15, side * 0.51);
    pauldron.scale.y = 0.65;
    pauldrons.add(pauldron);
  }
  const mageHat = new THREE.Group();
  const mageBrim = new THREE.Mesh(new THREE.CylinderGeometry(0.64, 0.65, 0.08, 20), bodyMat);
  mageBrim.position.y = 1.91;
  const magePoint = new THREE.Mesh(new THREE.ConeGeometry(0.38, 0.56, 16), capMat);
  magePoint.position.set(-0.07, 2.18, 0);
  magePoint.rotation.z = 0.22;
  mageHat.add(mageBrim, magePoint);
  bodyGroup.add(hood, pauldrons, mageHat);
  hood.visible = pauldrons.visible = mageHat.visible = false;

  // Expressive glowing yellow/dark eyes on +X face
  const eyeMat = new THREE.MeshStandardMaterial({ color: INK_HEX, roughness: 0.2 });
  for (const ez of [-0.15, 0.15]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.085, 8, 8), eyeMat);
    eye.position.set(0.4, 1.64, ez);
    bodyGroup.add(eye);
  }

  // Weapon Arm Group (rotates on slash)
  const weaponArm = new THREE.Group();
  weaponArm.position.set(0.28, 0.96, 0.48);
  bodyGroup.add(weaponArm);

  // Golden Broadsword
  const swordMesh = new THREE.Group();
  const hilt = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.34, 8), inkMat);
  swordMesh.add(hilt);
  const guard = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.1, 0.44), goldMat);
  guard.position.y = 0.18;
  swordMesh.add(guard);
  const blade = new THREE.Mesh(
    new THREE.BoxGeometry(0.08, 1.22, 0.2),
    new THREE.MeshStandardMaterial({
      color: YELLOW_HEX,
      emissive: 0xfacc15,
      emissiveIntensity: 0.45,
      roughness: 0.2,
      metalness: 0.75,
    })
  );
  blade.position.y = 0.82;
  addOutlineEdges(blade);
  swordMesh.add(blade);
  swordMesh.rotation.z = -Math.PI * 0.35;
  weaponArm.add(swordMesh);

  // Recurve Bow for Room 4
  const bowMesh = new THREE.Group();
  const bowArc = new THREE.Mesh(
    new THREE.TorusGeometry(0.55, 0.065, 8, 18, Math.PI),
    goldMat
  );
  bowArc.rotation.z = -Math.PI * 0.5;
  bowMesh.add(bowArc);
  bowMesh.position.set(0.22, 0, -0.45);
  bowMesh.visible = false;
  weaponArm.add(bowMesh);

  const focus = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.26),
    new THREE.MeshStandardMaterial({ color: 0xe9d7ff, emissive: 0xb27aff, emissiveIntensity: 1.2 }),
  );
  focus.position.set(0.36, 0.53, 0);
  focus.scale.y = 1.35;
  focus.visible = false;
  weaponArm.add(focus);

  const setHeroAppearance = (hero: Hero) => {
    bodyMat.color.set(hero.armor);
    capMat.color.set(hero.color);
    cape.material.color.set(hero.armor).lerp(new THREE.Color(hero.color), 0.42);
    hood.visible = hero.id === 'exile';
    pauldrons.visible = hero.id === 'vanguard';
    mageHat.visible = focus.visible = hero.id === 'arcanist';
    capBrim.visible = false;
    capDome.visible = hero.id === 'vanguard';
    swordMesh.visible = !focus.visible;
    bowMesh.visible = false;
  };

  // Glowing 3D Slash Crescent Fan
  const slashArcMesh = new THREE.Mesh(
    new THREE.RingGeometry(1.15, 2.55, 20, 1, -Math.PI * 0.45, Math.PI * 0.9),
    new THREE.MeshBasicMaterial({
      color: YELLOW_HEX,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
    })
  );
  slashArcMesh.rotation.x = -Math.PI / 2;
  slashArcMesh.position.set(0.3, 0.85, 0);
  slashArcMesh.visible = false;
  root.add(slashArcMesh);

  // Carried Knowledge Orb overhead
  const carriedOrbMesh = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.38, 1),
    new THREE.MeshStandardMaterial({
      color: YELLOW_HEX,
      emissive: 0xfacc15,
      emissiveIntensity: 0.95,
      roughness: 0.18,
      metalness: 0.6,
    })
  );
  carriedOrbMesh.position.set(0, 2.55, 0);
  carriedOrbMesh.visible = false;
  root.add(carriedOrbMesh);

  const sync: PlayerModel3D['sync'] = ({
    x,
    z,
    aimAngle,
    walkDist,
    slashTimer,
    hurtFlash,
    invulnTimer,
    carryingOrb,
    squashX,
    squashY,
    beatPhase,
    useBow,
  }) => {
    root.position.set(x, 0, z);
    // In Three.js XZ plane, +X is angle 0, +Z is +PI/2 -> rotating around Y by -aimAngle points +X toward aimAngle
    root.rotation.y = -aimAngle;

    const beatBounce = Math.abs(Math.sin(beatPhase * Math.PI * 2)) * 0.07;
    bodyGroup.scale.set(squashX, squashY, squashX);
    bodyGroup.position.y = beatBounce;

    const stride = Math.sin(walkDist * 0.11) * 0.48;
    leftLeg.rotation.z = stride;
    rightLeg.rotation.z = -stride;

    swordMesh.visible = !focus.visible && !useBow;
    bowMesh.visible = !focus.visible && useBow;
    focus.rotation.y = beatPhase * Math.PI * 2;

    if (swordMesh.visible && slashTimer > 0) {
      const progress = 1 - slashTimer / 0.18;
      weaponArm.rotation.y = -1.2 + progress * 2.5;
      slashArcMesh.visible = true;
      slashArcMesh.rotation.z = -0.7 + progress * 1.4;
      (slashArcMesh.material as THREE.MeshBasicMaterial).opacity = 0.9 * (1 - progress * 0.6);
    } else {
      weaponArm.rotation.y = 0;
      slashArcMesh.visible = false;
    }

    if (hurtFlash > 0) {
      bodyMat.emissive.setHex(0xffffff);
      bodyMat.emissiveIntensity = 0.85;
    } else if (invulnTimer > 0 && Math.floor(invulnTimer * 20) % 2 === 0) {
      bodyMat.emissive.setHex(0x22d3ee);
      bodyMat.emissiveIntensity = 0.45;
    } else {
      bodyMat.emissive.setHex(0x000000);
      bodyMat.emissiveIntensity = 0;
    }

    carriedOrbMesh.visible = carryingOrb;
    if (carryingOrb) {
      carriedOrbMesh.rotation.y += 0.08;
      carriedOrbMesh.position.y = 2.55 + Math.sin(beatPhase * Math.PI * 2) * 0.14;
    }
  };

  return {
    root,
    bodyGroup,
    leftLeg,
    rightLeg,
    weaponArm,
    swordMesh,
    bowMesh,
    slashArcMesh,
    carriedOrbMesh,
    shadowDisc,
    bodyMat,
    capMat,
    setHeroAppearance,
    sync,
  };
}

export interface MonsterModel3D {
  root: THREE.Group;
  rig: THREE.Group;
  leftArm: THREE.Group;
  rightArm: THREE.Group;
  bodyMat: THREE.MeshStandardMaterial;
  telegraphRing: THREE.Mesh;
  slamWaveMesh: THREE.Mesh;
  rageAuraMesh: THREE.Mesh;
  lungeArrow: THREE.Mesh;
  sync: (opts: {
    x: number;
    z: number;
    playerX: number;
    playerZ: number;
    walkCycle: number;
    phase: string;
    phaseTimer: number;
    enraged: boolean;
    hurtFlash: number;
    slamRadiusWorld: number;
    lungeDirX: number;
    lungeDirZ: number;
    koTimer: number;
    defeated: boolean;
    beatPhase: number;
  }) => void;
}

export function createMonsterModel3D(shadowTex: THREE.CanvasTexture): MonsterModel3D {
  const root = new THREE.Group();

  const shadowDisc = new THREE.Mesh(
    new THREE.CircleGeometry(1.35, 24),
    new THREE.MeshBasicMaterial({
      map: shadowTex,
      transparent: true,
      opacity: 0.5,
      depthWrite: false,
    })
  );
  shadowDisc.rotation.x = -Math.PI / 2;
  shadowDisc.position.y = 0.015;
  root.add(shadowDisc);

  const rig = new THREE.Group();
  root.add(rig);

  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0xc026d3,
    roughness: 0.52,
    metalness: 0.18,
  });
  const armorMat = new THREE.MeshStandardMaterial({
    color: 0x3b0764,
    roughness: 0.38,
    metalness: 0.45,
  });
  const hornMat = new THREE.MeshStandardMaterial({
    color: YELLOW_HEX,
    roughness: 0.25,
    metalness: 0.2,
  });
  const eyeMat = new THREE.MeshStandardMaterial({
    color: 0xfef08a,
    emissive: 0xfacc15,
    emissiveIntensity: 1.4,
    roughness: 0.15,
  });

  // Legs
  for (const lz of [-0.48, 0.48]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.62, 0.48), armorMat);
    leg.position.set(0, 0.31, lz);
    leg.castShadow = true;
    addOutlineEdges(leg);
    rig.add(leg);
  }

  // Hulking Chest Torso
  const torso = new THREE.Mesh(new THREE.DodecahedronGeometry(0.95, 1), bodyMat);
  torso.scale.set(1.0, 1.15, 1.15);
  torso.position.set(0, 1.38, 0);
  torso.castShadow = true;
  addOutlineEdges(torso);
  rig.add(torso);

  // Shoulder Spikes
  for (const sz of [-0.95, 0.95]) {
    const pauldron = new THREE.Mesh(new THREE.ConeGeometry(0.38, 0.85, 6), armorMat);
    pauldron.position.set(0, 2.05, sz);
    pauldron.rotation.x = sz > 0 ? 0.45 : -0.45;
    addOutlineEdges(pauldron);
    rig.add(pauldron);
  }

  // Horned Head facing +X
  const head = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.82, 0.92), armorMat);
  head.position.set(0.32, 2.28, 0);
  head.castShadow = true;
  addOutlineEdges(head);
  rig.add(head);

  // Curved Horns
  for (const hz of [-0.36, 0.36]) {
    const horn = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.88, 8), hornMat);
    horn.position.set(0.28, 2.88, hz * 1.4);
    horn.rotation.x = hz > 0 ? 0.55 : -0.55;
    horn.rotation.z = -0.25;
    addOutlineEdges(horn);
    rig.add(horn);
  }

  // Glowing Eyes + Fanged Jaw
  for (const ez of [-0.22, 0.22]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.12, 8, 8), eyeMat);
    eye.position.set(0.76, 2.36, ez);
    rig.add(eye);
  }
  const jaw = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.22, 0.68), hornMat);
  jaw.position.set(0.68, 1.98, 0);
  rig.add(jaw);

  // Articulated Clawed Arms
  const leftArm = new THREE.Group();
  leftArm.position.set(0.1, 1.65, -1.05);
  const lFore = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.42, 0.42), bodyMat);
  lFore.position.set(0.35, -0.25, 0);
  addOutlineEdges(lFore);
  leftArm.add(lFore);
  rig.add(leftArm);

  const rightArm = new THREE.Group();
  rightArm.position.set(0.1, 1.65, 1.05);
  const rFore = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.42, 0.42), bodyMat);
  rFore.position.set(0.35, -0.25, 0);
  addOutlineEdges(rFore);
  rightArm.add(rFore);
  rig.add(rightArm);

  // Rage Aura Ring
  const rageAuraMesh = new THREE.Mesh(
    new THREE.RingGeometry(1.35, 1.65, 28),
    new THREE.MeshBasicMaterial({
      color: 0xef4444,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.75,
      depthWrite: false,
    })
  );
  rageAuraMesh.rotation.x = -Math.PI / 2;
  rageAuraMesh.position.y = 0.04;
  rageAuraMesh.visible = false;
  root.add(rageAuraMesh);

  // Telegraph Danger Ring on Floor
  const telegraphRing = new THREE.Mesh(
    new THREE.RingGeometry(2.6, 3.2, 32),
    new THREE.MeshBasicMaterial({
      color: 0xf97316,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
    })
  );
  telegraphRing.rotation.x = -Math.PI / 2;
  telegraphRing.position.y = 0.05;
  telegraphRing.visible = false;
  root.add(telegraphRing);

  // Expanding Shockwave Slam Ring
  const slamWaveMesh = new THREE.Mesh(
    new THREE.RingGeometry(0.75, 1.0, 36),
    new THREE.MeshBasicMaterial({
      color: 0xef4444,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
    })
  );
  slamWaveMesh.rotation.x = -Math.PI / 2;
  slamWaveMesh.position.y = 0.06;
  slamWaveMesh.visible = false;
  root.add(slamWaveMesh);

  // Lunge Aim Telegraph Arrow on Floor
  const arrowShape = new THREE.Shape();
  arrowShape.moveTo(0, -0.35);
  arrowShape.lineTo(3.4, -0.35);
  arrowShape.lineTo(3.4, -0.75);
  arrowShape.lineTo(4.6, 0);
  arrowShape.lineTo(3.4, 0.75);
  arrowShape.lineTo(3.4, 0.35);
  arrowShape.lineTo(0, 0.35);
  arrowShape.closePath();
  const lungeArrow = new THREE.Mesh(
    new THREE.ShapeGeometry(arrowShape),
    new THREE.MeshBasicMaterial({
      color: 0xfacc15,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.8,
      depthWrite: false,
    })
  );
  lungeArrow.rotation.x = -Math.PI / 2;
  lungeArrow.position.y = 0.05;
  lungeArrow.visible = false;
  root.add(lungeArrow);

  const sync: MonsterModel3D['sync'] = ({
    x,
    z,
    playerX,
    playerZ,
    walkCycle,
    phase,
    phaseTimer,
    enraged,
    hurtFlash,
    slamRadiusWorld,
    lungeDirX,
    lungeDirZ,
    koTimer,
    defeated,
    beatPhase,
  }) => {
    root.visible = !defeated;
    if (defeated) return;

    root.position.set(x, 0, z);
    const faceAngle =
      phase === 'telegraph_lunge' || phase === 'lunge'
        ? Math.atan2(lungeDirZ, lungeDirX)
        : Math.atan2(playerZ - z, playerX - x);
    rig.rotation.y = -faceAngle;

    const bounce = Math.abs(Math.sin(walkCycle + beatPhase * Math.PI * 2)) * 0.14;
    rig.position.y = bounce;
    leftArm.rotation.z = Math.sin(walkCycle * 1.4) * 0.45;
    rightArm.rotation.z = -Math.sin(walkCycle * 1.4) * 0.45;

    if (hurtFlash > 0) {
      bodyMat.emissive.setHex(0xffffff);
      bodyMat.emissiveIntensity = 0.9;
    } else if (phase.startsWith('telegraph')) {
      bodyMat.emissive.setHex(0xf97316);
      bodyMat.emissiveIntensity = 0.65;
    } else if (enraged) {
      bodyMat.color.setHex(0xe11d48);
      bodyMat.emissive.setHex(0x991b1b);
      bodyMat.emissiveIntensity = 0.35;
    } else {
      bodyMat.color.setHex(0xc026d3);
      bodyMat.emissive.setHex(0x000000);
      bodyMat.emissiveIntensity = 0;
    }

    rageAuraMesh.visible = enraged && phase !== 'ko';
    if (rageAuraMesh.visible) {
      const s = 1 + Math.sin(beatPhase * Math.PI * 4) * 0.1;
      rageAuraMesh.scale.setScalar(s);
    }

    if (phase === 'telegraph_slam') {
      telegraphRing.visible = true;
      const pulse = 0.72 + Math.abs(Math.sin(phaseTimer * 18)) * 0.35;
      telegraphRing.scale.setScalar(pulse);
    } else {
      telegraphRing.visible = false;
    }

    if (phase === 'telegraph_lunge') {
      lungeArrow.visible = true;
      lungeArrow.rotation.z = faceAngle;
    } else {
      lungeArrow.visible = false;
    }

    if (phase === 'slam') {
      slamWaveMesh.visible = true;
      const rad = Math.max(0.5, slamRadiusWorld);
      slamWaveMesh.scale.setScalar(rad);
    } else {
      slamWaveMesh.visible = false;
    }

    if (phase === 'ko') {
      const fall = 1 - Math.max(0, koTimer / 0.42);
      rig.rotation.z = fall * 1.35;
      rig.scale.setScalar(1 - fall * 0.45);
    } else {
      rig.rotation.z = 0;
      rig.scale.setScalar(1);
    }
  };

  return {
    root,
    rig,
    leftArm,
    rightArm,
    bodyMat,
    telegraphRing,
    slamWaveMesh,
    rageAuraMesh,
    lungeArrow,
    sync,
  };
}

export interface BossModel3D {
  root: THREE.Group;
  rig: THREE.Group;
  haloInner: THREE.Mesh;
  haloOuter: THREE.Mesh;
  bodyMat: THREE.MeshStandardMaterial;
  portalGroup: THREE.Group;
  sync: (opts: {
    x: number;
    z: number;
    portalX: number;
    portalZ: number;
    hurtFlash: number;
    defeated: boolean;
    portalActive: boolean;
    elapsed: number;
    beatPhase: number;
  }) => void;
}

export function createBossModel3D(shadowTex: THREE.CanvasTexture): BossModel3D {
  const root = new THREE.Group();

  const shadowDisc = new THREE.Mesh(
    new THREE.CircleGeometry(1.75, 24),
    new THREE.MeshBasicMaterial({
      map: shadowTex,
      transparent: true,
      opacity: 0.55,
      depthWrite: false,
    })
  );
  shadowDisc.rotation.x = -Math.PI / 2;
  shadowDisc.position.y = 0.015;
  root.add(shadowDisc);

  const rig = new THREE.Group();
  root.add(rig);

  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0x4c1d95,
    roughness: 0.4,
    metalness: 0.35,
  });
  const goldMat = new THREE.MeshStandardMaterial({
    color: GOLD_HEX,
    roughness: 0.2,
    metalness: 0.85,
  });
  const neonEyeMat = new THREE.MeshStandardMaterial({
    color: YELLOW_HEX,
    emissive: 0xf43f5e,
    emissiveIntensity: 1.5,
  });

  // Armored Robe Base
  const robe = new THREE.Mesh(new THREE.ConeGeometry(1.25, 2.5, 10), bodyMat);
  robe.position.y = 1.45;
  robe.castShadow = true;
  addOutlineEdges(robe, GOLD_HEX);
  rig.add(robe);

  // Chest Crest
  const chest = new THREE.Mesh(new THREE.OctahedronGeometry(0.85, 0), goldMat);
  chest.position.set(0, 2.35, 0.25);
  rig.add(chest);

  // Horned Crown Mask
  const head = new THREE.Mesh(new THREE.BoxGeometry(1.05, 1.05, 0.95), bodyMat);
  head.position.set(0, 3.3, 0);
  addOutlineEdges(head, GOLD_HEX);
  rig.add(head);

  for (const side of [-1, 1]) {
    const crownHorn = new THREE.Mesh(new THREE.ConeGeometry(0.22, 1.15, 6), goldMat);
    crownHorn.position.set(side * 0.52, 4.05, 0);
    crownHorn.rotation.z = -side * 0.35;
    rig.add(crownHorn);

    const eye = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.14, 0.1), neonEyeMat);
    eye.position.set(side * 0.24, 3.35, 0.48);
    rig.add(eye);
  }

  // Orbiting Golden Runic Halos
  const haloInner = new THREE.Mesh(new THREE.TorusGeometry(1.75, 0.09, 8, 32), goldMat);
  haloInner.position.y = 2.4;
  rig.add(haloInner);

  const haloOuter = new THREE.Mesh(
    new THREE.TorusGeometry(2.25, 0.07, 8, 36),
    new THREE.MeshStandardMaterial({
      color: 0xec4899,
      emissive: 0xec4899,
      emissiveIntensity: 0.9,
    })
  );
  haloOuter.position.y = 2.4;
  rig.add(haloOuter);

  const label = createBillboardLabel('RHYTHM WARDEN', 3.0, 0.82, {
    bg: '#4c1d95',
    textColor: '#fde047',
    subtext: '[E] to Battle',
  });
  label.position.set(0, 5.15, 0);
  rig.add(label);

  // Victory Exit Portal Group (revealed when Boss defeated)
  const portalGroup = new THREE.Group();
  const portalBase = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.65, 0.25, 24), goldMat);
  portalBase.position.y = 0.125;
  portalGroup.add(portalBase);

  const portalRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.3, 0.18, 12, 32),
    new THREE.MeshStandardMaterial({
      color: 0x4ade80,
      emissive: 0x22d3ee,
      emissiveIntensity: 1.4,
      roughness: 0.18,
    })
  );
  portalRing.position.y = 1.65;
  portalGroup.add(portalRing);

  const portalLabel = createBillboardLabel('VICTORY PORTAL!', 2.9, 0.8, {
    bg: '#15803d',
    textColor: '#fde047',
  });
  portalLabel.position.y = 3.45;
  portalGroup.add(portalLabel);
  portalGroup.visible = false;
  root.add(portalGroup);

  const sync: BossModel3D['sync'] = ({
    x,
    z,
    portalX,
    portalZ,
    hurtFlash,
    defeated,
    portalActive,
    elapsed,
    beatPhase,
  }) => {
    rig.visible = !defeated;
    shadowDisc.visible = !defeated;
    if (!defeated) {
      rig.position.set(x, Math.sin(beatPhase * Math.PI * 2) * 0.22, z);
      shadowDisc.position.set(x, 0.015, z);
      haloInner.rotation.x = elapsed * 1.4;
      haloInner.rotation.y = elapsed * 1.1;
      haloOuter.rotation.x = -elapsed * 1.1;
      haloOuter.rotation.z = elapsed * 1.6;
      if (hurtFlash > 0) {
        bodyMat.emissive.setHex(0xffffff);
        bodyMat.emissiveIntensity = 0.9;
      } else {
        bodyMat.emissive.setHex(0x000000);
        bodyMat.emissiveIntensity = 0;
      }
    }

    portalGroup.visible = portalActive;
    if (portalActive) {
      portalGroup.position.set(portalX, 0, portalZ);
      portalRing.rotation.y = elapsed * 2.2;
      portalRing.scale.setScalar(1 + Math.sin(elapsed * 5) * 0.08);
    }
  };

  return {
    root,
    rig,
    haloInner,
    haloOuter,
    bodyMat,
    portalGroup,
    sync,
  };
}

export function createKnowledgeOrb3D(): THREE.Group {
  const g = new THREE.Group();
  const core = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.48, 1),
    new THREE.MeshStandardMaterial({
      color: YELLOW_HEX,
      emissive: 0xfacc15,
      emissiveIntensity: 1.15,
      roughness: 0.15,
      metalness: 0.6,
    })
  );
  core.position.y = 0.95;
  core.castShadow = true;
  g.add(core);

  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(0.7, 0.06, 8, 24),
    new THREE.MeshBasicMaterial({ color: 0x22d3ee })
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.95;
  g.add(ring);

  const label = createBillboardLabel('KNOWLEDGE ORB', 2.4, 0.65, {
    bg: '#4c1d95',
    textColor: '#fde047',
  });
  label.position.y = 2.05;
  g.add(label);
  return g;
}

export interface HolePedestal3D {
  group: THREE.Group;
  ringMat: THREE.MeshStandardMaterial;
  coreMat: THREE.MeshStandardMaterial;
}

export function createHolePedestal3D(labelText: string): HolePedestal3D {
  const group = new THREE.Group();
  const stoneMat = new THREE.MeshStandardMaterial({ color: 0x3b0764, roughness: 0.78 });
  const ringMat = new THREE.MeshStandardMaterial({
    color: 0x22d3ee,
    emissive: 0x22d3ee,
    emissiveIntensity: 0.45,
    roughness: 0.3,
  });
  const coreMat = new THREE.MeshStandardMaterial({
    color: 0x1e0836,
    emissive: 0x7e22ce,
    emissiveIntensity: 0.35,
    roughness: 0.4,
  });

  const base = new THREE.Mesh(new THREE.CylinderGeometry(1.18, 1.32, 0.28, 20), stoneMat);
  base.position.y = 0.14;
  base.receiveShadow = true;
  addOutlineEdges(base);
  group.add(base);

  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.14, 10, 24), ringMat);
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.32;
  group.add(ring);

  const well = new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.82, 0.1, 20), coreMat);
  well.position.y = 0.28;
  group.add(well);

  const label = createBillboardLabel(labelText, 2.8, 0.76);
  label.position.set(0, 1.55, 0);
  group.add(label);

  return { group, ringMat, coreMat };
}

export interface ChestProp3D {
  group: THREE.Group;
  lidPivot: THREE.Group;
  gemMesh: THREE.Mesh;
  bodyMat: THREE.MeshStandardMaterial;
}

export function createTreasureChest3D(): ChestProp3D {
  const group = new THREE.Group();
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x7e22ce, roughness: 0.55, metalness: 0.2 });
  const goldMat = new THREE.MeshStandardMaterial({ color: GOLD_HEX, roughness: 0.25, metalness: 0.8 });

  const base = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.85, 1.25), bodyMat);
  base.position.y = 0.425;
  base.castShadow = true;
  base.receiveShadow = true;
  addOutlineEdges(base);
  group.add(base);

  const band = new THREE.Mesh(new THREE.BoxGeometry(1.82, 0.16, 1.32), goldMat);
  band.position.y = 0.82;
  group.add(band);

  const lidPivot = new THREE.Group();
  lidPivot.position.set(0, 0.86, -0.62);
  const lid = new THREE.Mesh(new THREE.BoxGeometry(1.78, 0.46, 1.26), bodyMat);
  lid.position.set(0, 0.23, 0.62);
  lid.castShadow = true;
  addOutlineEdges(lid);
  lidPivot.add(lid);

  const clasp = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.28, 0.14), goldMat);
  clasp.position.set(0, 0.05, 1.26);
  lidPivot.add(clasp);
  group.add(lidPivot);

  const gemMesh = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.34, 0),
    new THREE.MeshStandardMaterial({
      color: 0x4ade80,
      emissive: 0x4ade80,
      emissiveIntensity: 1.0,
    })
  );
  gemMesh.position.y = 1.05;
  gemMesh.visible = false;
  group.add(gemMesh);

  return { group, lidPivot, gemMesh, bodyMat };
}

export interface RunePlateProp3D {
  group: THREE.Group;
  slabMat: THREE.MeshStandardMaterial;
  glyphMat: THREE.MeshStandardMaterial;
}

export function createRunePlate3D(labelText: string): RunePlateProp3D {
  const group = new THREE.Group();
  const slabMat = new THREE.MeshStandardMaterial({ color: 0x4c1d95, roughness: 0.68 });
  const glyphMat = new THREE.MeshStandardMaterial({
    color: 0x22d3ee,
    emissive: 0x22d3ee,
    emissiveIntensity: 0.5,
    roughness: 0.3,
  });

  const slab = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.24, 2.3), slabMat);
  slab.position.y = 0.12;
  slab.receiveShadow = true;
  addOutlineEdges(slab);
  group.add(slab);

  const glyph = new THREE.Mesh(new THREE.TorusGeometry(0.75, 0.11, 8, 20), glyphMat);
  glyph.rotation.x = Math.PI / 2;
  glyph.position.y = 0.26;
  group.add(glyph);

  const label = createBillboardLabel(labelText, 3.1, 0.86, { fitText: true });
  label.position.set(0, 1.45, 0);
  group.add(label);

  return { group, slabMat, glyphMat };
}

export interface ArcheryTargetProp3D {
  group: THREE.Group;
  ringOuterMat: THREE.MeshStandardMaterial;
}

export function createArcheryTarget3D(labelText: string): ArcheryTargetProp3D {
  const group = new THREE.Group();
  const woodMat = new THREE.MeshStandardMaterial({ color: 0x581c87, roughness: 0.8 });
  const ringOuterMat = new THREE.MeshStandardMaterial({
    color: YELLOW_HEX,
    emissive: 0xfacc15,
    emissiveIntensity: 0.35,
    roughness: 0.35,
  });

  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, 1.4, 8), woodMat);
  post.position.y = 0.7;
  post.castShadow = true;
  group.add(post);

  const outerDisc = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.22, 20), ringOuterMat);
  outerDisc.rotation.x = Math.PI / 2;
  outerDisc.position.y = 1.55;
  outerDisc.castShadow = true;
  addOutlineEdges(outerDisc);
  group.add(outerDisc);

  const midDisc = new THREE.Mesh(
    new THREE.CylinderGeometry(0.58, 0.58, 0.26, 20),
    new THREE.MeshStandardMaterial({ color: 0xec4899, roughness: 0.4 })
  );
  midDisc.rotation.x = Math.PI / 2;
  midDisc.position.y = 1.55;
  group.add(midDisc);

  const bull = new THREE.Mesh(
    new THREE.CylinderGeometry(0.24, 0.24, 0.3, 16),
    new THREE.MeshStandardMaterial({ color: YELLOW_HEX, emissive: 0xfacc15, emissiveIntensity: 0.8 })
  );
  bull.rotation.x = Math.PI / 2;
  bull.position.y = 1.55;
  group.add(bull);

  const label = createBillboardLabel(labelText, 3.95, 1.975, { multiline: true });
  label.position.set(0, 3.6, 0);
  group.add(label);

  return { group, ringOuterMat };
}

export function createArrowMesh3D(): THREE.Group {
  const g = new THREE.Group();
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(0.05, 0.05, 1.15, 8),
    new THREE.MeshStandardMaterial({ color: YELLOW_HEX, emissive: 0xfacc15, emissiveIntensity: 0.5 })
  );
  shaft.rotation.z = Math.PI / 2;
  g.add(shaft);

  const tip = new THREE.Mesh(
    new THREE.ConeGeometry(0.14, 0.34, 8),
    new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x22d3ee, emissiveIntensity: 0.8 })
  );
  tip.rotation.z = -Math.PI / 2;
  tip.position.x = 0.65;
  g.add(tip);
  return g;
}

export function disposeObject3D(obj: THREE.Object3D): void {
  obj.traverse((child) => {
    const anyChild = child as unknown as {
      geometry?: THREE.BufferGeometry;
      material?: THREE.Material | THREE.Material[];
    };
    if (anyChild.geometry) {
      anyChild.geometry.dispose();
    }
    if (anyChild.material) {
      const mats = Array.isArray(anyChild.material) ? anyChild.material : [anyChild.material];
      for (const m of mats) {
        const spriteMat = m as THREE.SpriteMaterial;
        if (spriteMat.map) spriteMat.map.dispose();
        m.dispose();
      }
    }
  });
}
