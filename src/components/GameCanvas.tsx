import { getAnswerOptions } from '../game/answerOptions';
import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  ARENA_H,
  applyMonsterHit,
  type SlashHitResult,
  ARENA_W,
  WALL_PAD,
  clampPlayerToArena,
  createInitialPlayer,
  createRoom1Monster,
  enforceRoomBarriers,
  evaluatePlayerSlash,
  findNearbyChest,
  isPlayerAtNorthDoor,
  layoutRunePlates,
  stepRoom1Monster,
} from '../game/combatLogic';
import {
  ArcheryTargetProp3D,
  ChestProp3D,
  HolePedestal3D,
  RunePlateProp3D,
  createArcheryTarget3D,
  createArrowMesh3D,
  createBossModel3D,
  createContactShadowTexture,
  createDungeonShell3D,
  createHolePedestal3D,
  createKnowledgeOrb3D,
  createMonsterModel3D,
  createPlayerModel3D,
  createRunePlate3D,
  createStoneBumpTexture,
  createTreasureChest3D,
  disposeObject3D,
} from '../game/models3d';
import {
  ROOM_PALETTES_3D,
  WORLD_SCALE,
  simToWorldX,
  simToWorldZ,
  worldToSimX,
  worldToSimY,
} from '../game/world3dMath';
import {
  ArrowEntity,
  BossState,
  ChestEntity,
  DungeonDataset,
  FloatingText,
  GameState,
  HoleEntity,
  HudSnapshot,
  MonsterEntity,
  OrbEntity,
  Particle,
  PlateEntity,
  PlayerEntity,
  QuestionItem,
  RunStats,
  TargetEntity,
} from '../game/types';
import { ARCANE_BLAST_DAMAGE, type Hero } from '../game/heroes';
import { soundEngine } from '../audio/soundEngine';

interface GameCanvasProps {
  gameState: GameState;
  hero: Hero;
  dataset: DungeonDataset;
  runKey: number;
  initialRoom?: number;
  bossModalOpen: boolean;
  bossRoundAdvanceSignal: number;
  bossWrongSignal: number;
  onHudUpdate: (snapshot: HudSnapshot) => void;
  onBossCutsceneChange?: (active: boolean) => void;
  onOpenBossModal: (bossHp: number, roundIndex: number) => void;
  onFinishRun: (stats: RunStats) => void;
  bestScore: number;
}

const PARTICLE_POOL_SIZE = 120;
const POPUP_POOL_SIZE = 16;

// Pre-allocated scratch helpers outside the render loop (Zero-GC)
const _vec3 = new THREE.Vector3();
const _lookTarget = new THREE.Vector3();
const _desiredCamPos = new THREE.Vector3();
const _dummyObj = new THREE.Object3D();
const _tmpColor = new THREE.Color();
const _ndc = new THREE.Vector2();
const _raycaster = new THREE.Raycaster();
const _aimPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.6);
const _aimHit = new THREE.Vector3();

function detectSoftwareWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl2');
    if (!gl) return true;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const param = ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER;
    const gpu = String(gl.getParameter(param) ?? '');
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return /SwiftShader|llvmpipe|softpipe|Software|Basic Render/i.test(gpu);
  } catch {
    return true;
  }
}

function makeParticlePool(): Particle[] {
  return Array.from({ length: PARTICLE_POOL_SIZE }, () => ({
    active: false,
    x: 0,
    y: 0,
    vx: 0,
    vy: 0,
    size: 5,
    color: '#fde047',
    life: 0,
    maxLife: 0.4,
  }));
}

function makePopupPool(): FloatingText[] {
  return Array.from({ length: POPUP_POOL_SIZE }, () => ({
    active: false,
    x: 0,
    y: 0,
    vy: -45,
    text: '',
    color: '#fde047',
    life: 0,
    maxLife: 0.8,
    scale: 1,
  }));
}

function createPopupSpriteTexture(text: string, color: string): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 72;
  const ctx = canvas.getContext('2d')!;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '900 36px "Fredoka", "Nunito", sans-serif';
  ctx.lineWidth = 9;
  ctx.strokeStyle = '#090514';
  ctx.strokeText(text, 128, 36);
  ctx.fillStyle = color;
  ctx.fillText(text, 128, 36);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function getRoomTitle(q: QuestionItem, roomIndex: number): string {
  const num = roomIndex + 1;
  switch (q.room_type) {
    case 'monster_arena':
      return `Room ${num} · Monster Arena`;
    case 'treasure_chamber':
      return `Room ${num} · Treasure Chamber`;
    case 'ancient_trial':
      return `Room ${num} · Ancient Trial`;
    case 'archers_trial':
      return `Room ${num} · Archer's Trial`;
    case 'boss_chamber':
      return `Room ${num} · Guardian's Chamber`;
  }
}

export const GameCanvas: React.FC<GameCanvasProps> = ({
  gameState,
  hero,
  dataset,
  runKey,
  initialRoom = 0,
  bossModalOpen,
  bossRoundAdvanceSignal,
  bossWrongSignal,
  onHudUpdate,
  onBossCutsceneChange,
  onOpenBossModal,
  onFinishRun,
  bestScore,
}) => {
  const [chestPreview, setChestPreview] = useState<{ chest: ChestEntity; key: number } | null>(null);
  const chestPreviewElements = useRef(new Map<number, { chest: ChestEntity; element: HTMLDivElement }>());
  const mountRef = useRef<HTMLDivElement | null>(null);
  const propsRef = useRef({
    gameState,
    hero,
    dataset,
    bossModalOpen,
    onHudUpdate,
    onBossCutsceneChange,
    onOpenBossModal,
    onFinishRun,
    bestScore,
  });

  propsRef.current = {
    gameState,
    hero,
    dataset,
    bossModalOpen,
    onHudUpdate,
    onBossCutsceneChange,
    onOpenBossModal,
    onFinishRun,
    bestScore,
  };

  const simRef = useRef({
    roomIndex: 0,
    roomCleared: false,
    score: 0,
    combo: 0,
    comboTimer: 0,
    roomsCleared: 0,
    damageTaken: 0,
    elapsedSeconds: 0,
    hitstopTimer: 0,
    shakeTrauma: 0,
    beatTime: 0,
    aimX: ARENA_W / 2,
    aimY: ARENA_H / 2 - 80,
    toastText: 'Left Click to attack! Dodge the monster telegraphs with Space.',
    toastTone: 'info' as 'info' | 'good' | 'bad',
    toastTimer: 4.5,
    player: createInitialPlayer() as PlayerEntity,
    monster: createRoom1Monster() as MonsterEntity,
    orb: { active: false, x: 0, y: 0, radius: 18, bobPhase: 0 } as OrbEntity,
    holes: [] as HoleEntity[],
    chests: [] as ChestEntity[],
    plates: [] as PlateEntity[],
    plateResetTimer: 0,
    expectedSequence: [] as string[],
    sequenceProgress: 0,
    targets: [] as TargetEntity[],
    arrows: [] as ArrowEntity[],
    spells: [] as (Pick<ArrowEntity, 'x' | 'y' | 'vx' | 'vy' | 'life'> & { damage: number })[],
    abilityCooldown: 0,
    dashSpeed: 560,
    boss: {
      x: ARENA_W / 2,
      y: 200,
      radius: 44,
      hp: 3,
      maxHp: 3,
      roundIndex: 0,
      hurtFlashTimer: 0,
      defeated: false,
      introPlayed: false,
      portalActive: false,
      portalX: ARENA_W / 2,
      portalY: 130,
    } as BossState,
    bossCutsceneActive: false,
    bossCutsceneStartMs: 0,
    bossCutsceneSlamPlayed: false,
    introStartMs: 0,
    particles: makeParticlePool(),
    popups: makePopupPool(),
    particleCursor: 0,
    popupCursor: 0,
    runEnded: false,
    lastHudKey: '',
    roomVisualDirty: true,
    camSnapRequested: true,
  });

  const setupRoomRef = useRef<(idx: number) => void>(() => {});

  const spawnBurst = (
    x: number,
    y: number,
    color: string,
    count: number,
    speed = 190
  ) => {
    const sim = simRef.current;
    for (let i = 0; i < count; i++) {
      const p = sim.particles[sim.particleCursor];
      sim.particleCursor = (sim.particleCursor + 1) % PARTICLE_POOL_SIZE;
      const a = Math.random() * Math.PI * 2;
      const sp = speed * (0.45 + Math.random() * 0.75);
      p.active = true;
      p.x = x;
      p.y = y;
      p.vx = Math.cos(a) * sp;
      p.vy = Math.sin(a) * sp;
      p.size = 4 + Math.random() * 5;
      p.color = color;
      p.maxLife = 0.25 + Math.random() * 0.25;
      p.life = p.maxLife;
    }
  };

  const spawnPopup = (
    x: number,
    y: number,
    text: string,
    color = '#fde047',
    scale = 1
  ) => {
    const sim = simRef.current;
    const f = sim.popups[sim.popupCursor];
    sim.popupCursor = (sim.popupCursor + 1) % POPUP_POOL_SIZE;
    f.active = true;
    f.x = x;
    f.y = y;
    f.vy = -52;
    f.text = text;
    f.color = color;
    f.maxLife = 0.85;
    f.life = 0.85;
    f.scale = scale;
  };

  const showToast = (text: string, tone: 'info' | 'good' | 'bad' = 'info') => {
    const sim = simRef.current;
    sim.toastText = text;
    sim.toastTone = tone;
    sim.toastTimer = 3.8;
  };

  setupRoomRef.current = (idx: number) => {
    const sim = simRef.current;
    const questions = propsRef.current.dataset.questions;
    const q = questions[idx] ?? questions[0];
    sim.roomIndex = idx;
    sim.roomCleared = false;
    sim.player.x = ARENA_W / 2;
    sim.player.y = ARENA_H - 110;
    sim.player.vx = 0;
    sim.player.vy = 0;
    sim.player.aimAngle = -Math.PI / 2;
    sim.player.carryingOrb = false;
    sim.arrows = [];
    sim.spells = [];
    sim.player.dashTimer = 0;
    sim.holes = [];
    sim.chests = [];
    sim.plates = [];
    sim.targets = [];
    sim.orb.active = false;
    sim.plateResetTimer = 0;
    sim.bossCutsceneActive = false;
    sim.bossCutsceneSlamPlayed = false;
    sim.lastHudKey = '';
    sim.roomVisualDirty = true;
    sim.camSnapRequested = true;
    propsRef.current.onBossCutsceneChange?.(false);

    if (q.room_type === 'monster_arena') {
      sim.monster = createRoom1Monster();
      const options = getAnswerOptions(q.choices, String(q.answer));
      sim.holes = options.map(({ label, correct }, i) => ({
        id: i,
        x: 195 + i * 190,
        y: 138,
        radius: 30,
        label,
        correct,
        solved: false,
        flashTimer: 0,
      }));
      soundEngine.setTheme('dungeon');
      showToast('Left Click to attack the Beast! Space to Dash.', 'info');
    } else if (q.room_type === 'treasure_chamber') {
      const options = getAnswerOptions(q.choices, String(q.answer));
      sim.chests = options.map(({ label, correct }, i) => ({
        id: i,
        x: 195 + i * 190,
        y: 210 + (i === 1 || i === 2 ? -25 : 20),
        width: 64,
        height: 48,
        label,
        isCorrect: correct,
        opened: false,
        trapped: false,
        openAnim: 0,
      }));
      soundEngine.setTheme('dungeon');
      showToast('Walk near a chest and press [E] to open it!', 'info');
    } else if (q.room_type === 'ancient_trial') {
      const seq =
        Array.isArray(q.sequence_steps) && q.sequence_steps.length > 0
          ? q.sequence_steps
          : Array.isArray(q.answer)
          ? q.answer
          : q.choices;
      sim.expectedSequence = seq.map((s) => String(s));
      sim.sequenceProgress = 0;
      sim.plates = layoutRunePlates(seq, q.choices);
      soundEngine.setTheme('dungeon');
      showToast('Walk across the Rune Plates in the exact order!', 'info');
    } else if (q.room_type === 'archers_trial') {
      const options = getAnswerOptions(q.choices, String(q.answer));
      sim.targets = options.map(({ label, correct }, i) => ({
        id: i,
        baseX: 195 + i * 190,
        x: 195 + i * 190,
        y: 145,
        radius: 34,
        label,
        isCorrect: correct,
        phase: i * 1.4,
        speed: 1.5 + (i % 2) * 0.5,
        hitState: 'idle',
        flashTimer: 0,
      }));
      soundEngine.setTheme('dungeon');
      showToast('Aim with mouse and Left Click to shoot the matching target!', 'info');
    } else if (q.room_type === 'boss_chamber') {
      const totalRounds = q.boss_rounds?.length ?? 3;
      sim.boss = {
        x: ARENA_W / 2,
        y: 215,
        radius: 46,
        hp: totalRounds,
        maxHp: totalRounds,
        roundIndex: 0,
        hurtFlashTimer: 0,
        defeated: false,
        introPlayed: false,
        portalActive: false,
        portalX: ARENA_W / 2,
        portalY: 135,
      };
      soundEngine.setTheme('boss');
      showToast('Approach the Rhythm Warden and press [E] to battle!', 'info');
    }
  };

  // Reset entire run when runKey or dataset changes
  useEffect(() => {
    const sim = simRef.current;
    sim.player = createInitialPlayer(hero.health);
    sim.abilityCooldown = 0;
    sim.score = 0;
    sim.combo = 0;
    sim.comboTimer = 0;
    sim.roomsCleared = 0;
    sim.damageTaken = 0;
    sim.elapsedSeconds = 0;
    sim.hitstopTimer = 0;
    sim.shakeTrauma = 0;
    sim.runEnded = false;
    sim.bossCutsceneActive = false;
    const startIdx =
      runKey === 1
        ? Math.max(0, Math.min(initialRoom, Math.max(0, dataset.questions.length - 1)))
        : 0;
    setupRoomRef.current(startIdx);
  }, [runKey, dataset, initialRoom, hero]);

  // Trigger dramatic camera sweep & sparks during the Main Menu Play intro cutscene
  useEffect(() => {
    if (gameState !== 'intro') return;
    const sim = simRef.current;
    sim.introStartMs = performance.now();
    sim.camSnapRequested = false;
    sim.player.squashX = 1.24;
    sim.player.squashY = 0.78;
    spawnBurst(sim.player.x, sim.player.y, '#fde047', 22, 210);
  }, [gameState, runKey]);

  // Handle Boss Modal hit feedback
  useEffect(() => {
    if (bossRoundAdvanceSignal === 0) return;
    const sim = simRef.current;
    const b = sim.boss;
    b.hp = Math.max(0, b.hp - 1);
    b.roundIndex += 1;
    b.hurtFlashTimer = 0.16;
    sim.score += 120;
    sim.combo += 1;
    sim.shakeTrauma = Math.min(1, sim.shakeTrauma + 0.5);
    spawnBurst(b.x, b.y, '#fde047', 24, 240);
    spawnPopup(b.x, b.y - 40, 'CRITICAL HIT!', '#fde047', 1.3);
    soundEngine.playSfx('hit');

    if (b.hp <= 0) {
      b.defeated = true;
      b.portalActive = true;
      sim.roomCleared = true;
      sim.roomsCleared = propsRef.current.dataset.questions.length;
      soundEngine.playSfx('victory');
      showToast('Rhythm Warden defeated! Step into the Exit Portal!', 'good');
    }
  }, [bossRoundAdvanceSignal]);

  // Handle Boss Modal wrong answer counterattack
  useEffect(() => {
    if (bossWrongSignal === 0) return;
    const sim = simRef.current;
    const dmg = 20;
    sim.player.hp = Math.max(0, sim.player.hp - dmg);
    sim.player.hurtFlashTimer = 0.25;
    sim.damageTaken += dmg;
    sim.combo = 0;
    sim.shakeTrauma = Math.min(1, sim.shakeTrauma + 0.65);
    spawnBurst(sim.player.x, sim.player.y, '#ef4444', 18, 200);
    spawnPopup(sim.player.x, sim.player.y - 30, `-${dmg} HP`, '#ef4444', 1.2);
    soundEngine.playSfx('hurt');

    if (sim.player.hp <= 0 && !sim.runEnded) {
      sim.runEnded = true;
      propsRef.current.onFinishRun({
        score: sim.score,
        bestScore: Math.max(propsRef.current.bestScore, sim.score),
        combo: sim.combo,
        roomsCleared: sim.roomsCleared,
        totalRooms: propsRef.current.dataset.questions.length,
        damageTaken: sim.damageTaken,
        elapsedSeconds: sim.elapsedSeconds,
        victory: false,
        filename: propsRef.current.dataset.filename,
      });
    }
  }, [bossWrongSignal]);

  // Main Three.js 3D Engine + Simulation Loop (mounted once)
  useEffect(() => {
    const mountEl = mountRef.current;
    if (!mountEl) return;

    const isSoftwareGl = detectSoftwareWebGL();
    const renderer = new THREE.WebGLRenderer({
      antialias: !isSoftwareGl,
      powerPreference: 'high-performance',
    });
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    renderer.setPixelRatio(isSoftwareGl ? 1 : Math.min(window.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = !isSoftwareGl;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const initW = mountEl.clientWidth || window.innerWidth;
    const initH = mountEl.clientHeight || window.innerHeight;
    renderer.setSize(initW, initH);
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    mountEl.innerHTML = '';
    mountEl.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(ROOM_PALETTES_3D.monster_arena.fogHex);
    scene.fog = new THREE.FogExp2(ROOM_PALETTES_3D.monster_arena.fogHex, 0.017);

    const camera = new THREE.PerspectiveCamera(48, initW / Math.max(1, initH), 0.2, 120);
    camera.position.set(0, 11.5, 13.5);
    camera.lookAt(0, 0.8, 0);

    // Studio Environment Reflections via RoomEnvironment (PMREM) on every device
    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envRT = pmremGenerator.fromScene(roomEnv, 0.04);
    scene.environment = envRT.texture;
    roomEnv.dispose();
    pmremGenerator.dispose();

    // Balanced Warm Key Light + Cool Hemisphere Fill
    const hemiLight = new THREE.HemisphereLight(0xc084fc, 0x1e0836, 0.9);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfff1c9, 1.85);
    keyLight.position.set(10, 18, 12);
    keyLight.castShadow = !isSoftwareGl;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.camera.near = 2;
    keyLight.shadow.camera.far = 48;
    keyLight.shadow.camera.left = -17;
    keyLight.shadow.camera.right = 17;
    keyLight.shadow.camera.top = 14;
    keyLight.shadow.camera.bottom = -14;
    keyLight.shadow.bias = -0.0005;
    keyLight.shadow.normalBias = 0.02;
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x22d3ee, 0.65);
    rimLight.position.set(-12, 9, -14);
    scene.add(rimLight);

    const maxAniso = renderer.capabilities.getMaxAnisotropy();
    const shadowTex = createContactShadowTexture();
    const bumpTex = createStoneBumpTexture();

    const dungeonShell = createDungeonShell3D(bumpTex, maxAniso);
    scene.add(dungeonShell.group);

    const chestAnchor = new THREE.Vector3();
    let activeChest: ChestEntity | null = null;
    let chestPreviewKey = 0;

    const player3D = createPlayerModel3D(shadowTex);
    scene.add(player3D.root);
    let appearance: Hero | undefined;

    const spellGroup = new THREE.Group();
    const spellGeometry = new THREE.SphereGeometry(0.22, 12, 8);
    const spellMaterial = new THREE.MeshBasicMaterial({ color: 0xc8a4ff });
    scene.add(spellGroup);

    const monster3D = createMonsterModel3D(shadowTex);
    scene.add(monster3D.root);

    const boss3D = createBossModel3D(shadowTex);
    scene.add(boss3D.root);

    const orb3D = createKnowledgeOrb3D();
    orb3D.visible = false;
    scene.add(orb3D);

    // Glowing floor aim reticle under cursor raycast
    const reticleMesh = new THREE.Mesh(
      new THREE.RingGeometry(0.42, 0.58, 24),
      new THREE.MeshBasicMaterial({
        color: 0xfde047,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.85,
        depthWrite: false,
      })
    );
    reticleMesh.rotation.x = -Math.PI / 2;
    reticleMesh.position.set(0, 0.04, 0);
    scene.add(reticleMesh);

    // Room-specific dynamic prop group
    const roomPropsGroup = new THREE.Group();
    scene.add(roomPropsGroup);

    let holeProps: HolePedestal3D[] = [];
    let chestProps: ChestProp3D[] = [];
    let plateProps: RunePlateProp3D[] = [];
    let targetProps: ArcheryTargetProp3D[] = [];
    let archersRailMesh: THREE.Mesh | null = null;
    const arrowMeshes: THREE.Group[] = [];
    const arrowsGroup = new THREE.Group();
    scene.add(arrowsGroup);

    // Zero-GC InstancedMesh for burst particles
    const particleGeo = new THREE.BoxGeometry(0.24, 0.24, 0.24);
    const particleMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const particleInstanced = new THREE.InstancedMesh(
      particleGeo,
      particleMat,
      PARTICLE_POOL_SIZE
    );
    particleInstanced.frustumCulled = false;
    particleInstanced.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    for (let i = 0; i < PARTICLE_POOL_SIZE; i++) {
      _dummyObj.scale.setScalar(0);
      _dummyObj.updateMatrix();
      particleInstanced.setMatrixAt(i, _dummyObj.matrix);
      particleInstanced.setColorAt(i, _tmpColor.setHex(0xfde047));
    }
    particleInstanced.instanceMatrix.needsUpdate = true;
    if (particleInstanced.instanceColor) particleInstanced.instanceColor.needsUpdate = true;
    scene.add(particleInstanced);

    // Pre-allocated floating popup sprites
    const popupSprites: { sprite: THREE.Sprite; lastText: string }[] = Array.from(
      { length: POPUP_POOL_SIZE },
      () => {
        const sp = new THREE.Sprite(
          new THREE.SpriteMaterial({
            transparent: true,
            depthTest: false,
            depthWrite: false,
          })
        );
        sp.visible = false;
        sp.scale.set(2.4, 0.68, 1);
        scene.add(sp);
        return { sprite: sp, lastText: '' };
      }
    );

    if (!isSoftwareGl) {
      renderer.compile(scene, camera);
    }

    const rebuildRoomVisuals = () => {
      const sim = simRef.current;
      const q = propsRef.current.dataset.questions[sim.roomIndex];
      if (!q) return;

      // Clear previous room dynamic props
      while (roomPropsGroup.children.length > 0) {
        const child = roomPropsGroup.children[0];
        roomPropsGroup.remove(child);
        disposeObject3D(child);
      }
      holeProps = [];
      chestProps = [];
      plateProps = [];
      targetProps = [];
      archersRailMesh = null;
      for (const am of arrowMeshes) {
        am.visible = false;
      }

      const pal = ROOM_PALETTES_3D[q.room_type];
      scene.background = new THREE.Color(pal.fogHex);
      if (scene.fog instanceof THREE.FogExp2) {
        scene.fog.color.setHex(pal.fogHex);
      }
      dungeonShell.applyRoomTheme(q.room_type, maxAniso);

      monster3D.root.visible = q.room_type === 'monster_arena' && !sim.monster.defeated;
      boss3D.root.visible = q.room_type === 'boss_chamber';
      orb3D.visible = q.room_type === 'monster_arena' && sim.orb.active;

      if (q.room_type === 'monster_arena') {
        holeProps = sim.holes.map((h) => {
          const prop = createHolePedestal3D(h.label);
          prop.group.position.set(simToWorldX(h.x), 0, simToWorldZ(h.y));
          roomPropsGroup.add(prop.group);
          return prop;
        });
      } else if (q.room_type === 'treasure_chamber') {
        chestProps = sim.chests.map((c) => {
          const prop = createTreasureChest3D();
          prop.group.position.set(simToWorldX(c.x), 0, simToWorldZ(c.y));
          roomPropsGroup.add(prop.group);
          return prop;
        });
      } else if (q.room_type === 'ancient_trial') {
        plateProps = sim.plates.map((pl) => {
          const prop = createRunePlate3D(pl.label);
          prop.group.position.set(simToWorldX(pl.x), 0, simToWorldZ(pl.y));
          prop.group.scale.setScalar(pl.size / 86);
          roomPropsGroup.add(prop.group);
          return prop;
        });
      } else if (q.room_type === 'archers_trial') {
        // Protective low barrier rail separating archer zone until target is hit
        const rail = new THREE.Mesh(
          new THREE.BoxGeometry(24, 0.35, 0.35),
          new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.45 })
        );
        rail.position.set(0, 0.18, simToWorldZ(322));
        rail.visible = !sim.roomCleared;
        roomPropsGroup.add(rail);
        archersRailMesh = rail;

        targetProps = sim.targets.map((t) => {
          const prop = createArcheryTarget3D(t.label);
          prop.group.position.set(simToWorldX(t.x), 0, simToWorldZ(t.y));
          roomPropsGroup.add(prop.group);
          return prop;
        });
      }

      sim.roomVisualDirty = false;
    };

    const keys = new Set<string>();
    let frameId = 0;
    let disposed = false;
    let lastTs = performance.now();

    const updateAimFromPointer = (clientX: number, clientY: number) => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return null;
      _ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
      _ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
      _raycaster.setFromCamera(_ndc, camera);

      const sim = simRef.current;
      const curQ = propsRef.current.dataset.questions[sim.roomIndex];
      if (curQ?.room_type === 'archers_trial' && targetProps.length > 0) {
        for (let i = 0; i < targetProps.length; i++) {
          const hits = _raycaster.intersectObject(targetProps[i].group, true);
          if (hits.length > 0 && sim.targets[i]) {
            return { x: sim.targets[i].x, y: sim.targets[i].y };
          }
        }
      }

      if (_raycaster.ray.intersectPlane(_aimPlane, _aimHit)) {
        const sx = Math.max(0, Math.min(ARENA_W, worldToSimX(_aimHit.x)));
        const sy = Math.max(0, Math.min(ARENA_H, worldToSimY(_aimHit.z)));
        return { x: sx, y: sy };
      }
      return null;
    };

    const damagePlayer = (amount: number, msg?: string) => {
      const sim = simRef.current;
      if (sim.runEnded) return;
      sim.player.hp = Math.max(0, sim.player.hp - amount);
      sim.damageTaken += amount;
      sim.combo = 0;
      sim.player.hurtFlashTimer = 0.22;
      sim.shakeTrauma = Math.min(1, sim.shakeTrauma + 0.55);
      spawnBurst(sim.player.x, sim.player.y, '#ef4444', 16, 180);
      spawnPopup(sim.player.x, sim.player.y - 34, `-${amount} HP`, '#ef4444', 1.2);
      soundEngine.playSfx('hurt');
      if (msg) showToast(msg, 'bad');

      if (sim.player.hp <= 0) {
        sim.runEnded = true;
        propsRef.current.onFinishRun({
          score: sim.score,
          bestScore: Math.max(propsRef.current.bestScore, sim.score),
          combo: sim.combo,
          roomsCleared: sim.roomsCleared,
          totalRooms: propsRef.current.dataset.questions.length,
          damageTaken: sim.damageTaken,
          elapsedSeconds: sim.elapsedSeconds,
          victory: false,
          filename: propsRef.current.dataset.filename,
        });
      }
    };

    const tryInteract = () => {
      const sim = simRef.current;
      const q = propsRef.current.dataset.questions[sim.roomIndex];
      if (!q) return;

      if (q.room_type === 'monster_arena') {
        if (sim.orb.active && Math.hypot(sim.player.x - sim.orb.x, sim.player.y - sim.orb.y) < 75) {
          sim.orb.active = false;
          sim.player.carryingOrb = true;
          soundEngine.playSfx('pickup');
          spawnBurst(sim.player.x, sim.player.y, '#fde047', 14, 160);
          showToast('Carry the Knowledge Orb into the matching Answer Hole!', 'good');
          return;
        }
        if (sim.player.carryingOrb) {
          for (const hole of sim.holes) {
            if (Math.hypot(sim.player.x - hole.x, sim.player.y - hole.y) < 68) {
              sim.player.carryingOrb = false;
              if (hole.correct) {
                hole.solved = true;
                sim.roomCleared = true;
                sim.roomsCleared += 1;
                sim.score += 150;
                sim.player.hp = Math.min(sim.player.maxHp, sim.player.hp + 10);
                soundEngine.playSfx('correct');
                spawnBurst(hole.x, hole.y, '#4ade80', 22, 220);
                spawnPopup(hole.x, hole.y - 30, '+150 SCORE!', '#4ade80', 1.25);
                showToast(`Correct! ${q.explanation} Walk through the North Door!`, 'good');
              } else {
                hole.flashTimer = 0.5;
                sim.orb.active = true;
                sim.orb.x = ARENA_W / 2;
                sim.orb.y = ARENA_H / 2 + 20;
                soundEngine.playSfx('wrong');
                damagePlayer(15, 'Wrong hole! Pick up the Orb and try again!');
              }
              return;
            }
          }
        }
      } else if (q.room_type === 'treasure_chamber' && !sim.roomCleared) {
        const closest = findNearbyChest(sim.player, sim.chests);
        if (closest) {
          closest.opened = true;
          soundEngine.playSfx('chest');
          if (closest.isCorrect) {
            sim.roomCleared = true;
            sim.roomsCleared += 1;
            sim.score += 160;
            sim.player.hp = Math.min(sim.player.maxHp, sim.player.hp + 20);
            soundEngine.playSfx('correct');
            spawnBurst(closest.x, closest.y, '#fde047', 24, 210);
            spawnPopup(closest.x, closest.y - 34, '+20 HP · +160!', '#4ade80', 1.25);
            showToast(`Treasure found! ${q.explanation} Head north!`, 'good');
          } else {
            closest.trapped = true;
            soundEngine.playSfx('wrong');
            damagePlayer(15, 'Trap sprung! Try another chest.');
          }
        }
      } else if (q.room_type === 'boss_chamber' && !sim.boss.defeated) {
        const d = Math.hypot(sim.player.x - sim.boss.x, sim.player.y - sim.boss.y);
        if (d < 165 && !sim.bossCutsceneActive) {
          if (!sim.boss.introPlayed) {
            sim.boss.introPlayed = true;
            sim.bossCutsceneActive = true;
            sim.bossCutsceneStartMs = performance.now();
            sim.bossCutsceneSlamPlayed = false;
            soundEngine.playSfx('telegraph');
            spawnBurst(sim.boss.x, sim.boss.y, '#ec4899', 26, 240);
            propsRef.current.onBossCutsceneChange?.(true);
          } else {
            propsRef.current.onOpenBossModal(sim.boss.hp, sim.boss.roundIndex);
          }
        }
      }
    };

    const handleMonsterHit = (hitRes: SlashHitResult) => {
      const sim = simRef.current;
      if (hitRes.hit) {
        sim.combo += 1;
        sim.comboTimer = 2.6;
        sim.score += 25 + sim.combo * 5;
        sim.hitstopTimer = hitRes.defeatedNow ? 0.08 : 0.045;
        sim.shakeTrauma = Math.min(1, sim.shakeTrauma + (hitRes.defeatedNow ? 0.7 : 0.32));
        soundEngine.playSfx('hit');
        spawnBurst(sim.monster.x, sim.monster.y, '#fde047', hitRes.defeatedNow ? 26 : 12, 220);
        spawnPopup(
          sim.monster.x + (Math.random() - 0.5) * 18,
          sim.monster.y - 44,
          `-${hitRes.damage}!`,
          '#fde047',
          hitRes.defeatedNow ? 1.45 : 1.15
        );
        if (hitRes.defeatedNow) {
          showToast('Monster defeated! Grab the Knowledge Orb!', 'good');
        } else if (sim.monster.enraged && sim.monster.hp > 0 && sim.monster.hp <= 60) {
          showToast('The Beast is ENRAGED! Watch out for faster lunges!', 'info');
        }
      }
    };

    const hitTrialTarget = (t: TargetEntity, question: QuestionItem) => {
      const sim = simRef.current;
      if (t.isCorrect) {
        t.hitState = 'hit_ok';
        sim.roomCleared = true;
        sim.roomsCleared += 1;
        sim.score += 160;
        sim.player.hp = Math.min(sim.player.maxHp, sim.player.hp + 10);
        soundEngine.playSfx('correct');
        spawnBurst(t.x, t.y, '#4ade80', 24, 230);
        spawnPopup(t.x, t.y - 30, 'BULLSEYE!', '#4ade80', 1.3);
        showToast(`Bullseye! ${question.explanation} Enter North Door!`, 'good');
      } else {
        t.hitState = 'hit_bad';
        t.flashTimer = 0.5;
        soundEngine.playSfx('wrong');
        damagePlayer(12, 'Wrong target! Aim again!');
      }
    };

    const castBolt = (damage: number, speed: number, life: number) => {
      const sim = simRef.current;
      const { x, y, aimAngle: angle } = sim.player;
      sim.spells.push({
        x, y, vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed,
        life, damage,
      });
      soundEngine.playSfx('cast');
    };

    const handleLeftClickAction = (worldX: number, worldY: number) => {
      const { gameState: gs, bossModalOpen: bOpen, dataset, hero } = propsRef.current;
      const sim = simRef.current;
      if (gs !== 'playing' || bOpen || sim.bossCutsceneActive || sim.runEnded) return;

      const q = dataset.questions[sim.roomIndex];
      const p = sim.player;
      if (!q || p.slashCooldown > 0) return;

      soundEngine.unlock();
      const angle = Math.atan2(worldY - p.y, worldX - p.x);
      p.aimAngle = angle;

      if (hero.id === 'arcanist') {
        p.slashCooldown = 0.44;
        castBolt(hero.damage, 760, 1.15);
      } else if (q.room_type === 'archers_trial') {
        p.slashCooldown = 0.28;
        const speed = 560;
        sim.arrows.push({
          x: p.x + Math.cos(angle) * 24,
          y: p.y + Math.sin(angle) * 24,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed,
          angle,
          life: 2.0,
          active: true,
        });
        soundEngine.playSfx('bow');
      } else {
        p.slashTimer = 0.18;
        p.slashCooldown = 0.24;
        p.slashAngle = angle;
        p.squashX = 1.18;
        p.squashY = 0.86;
        soundEngine.playSfx('slash');
        if (q.room_type === 'monster_arena') {
          handleMonsterHit(evaluatePlayerSlash(p, sim.monster, angle, sim.combo, hero.damage));
        }
      }
    };

    const onKeyDown = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      keys.add(k);
      const { gameState: gs, bossModalOpen: bOpen } = propsRef.current;
      if (gs !== 'playing' || bOpen || simRef.current.bossCutsceneActive) return;

      if (k === 'q') {
        if (e.repeat) return;
        const sim = simRef.current;
        const { hero, dataset } = propsRef.current;
        if (sim.abilityCooldown > 0 || sim.runEnded) return;
        const p = sim.player;
        const inCombat = dataset.questions[sim.roomIndex]?.room_type === 'monster_arena' &&
          !sim.monster.defeated && sim.monster.phase !== 'ko';
        if (hero.id === 'exile') {
          p.dashDirX = Math.cos(p.aimAngle);
          p.dashDirY = Math.sin(p.aimAngle);
          p.dashTimer = 0.24;
          p.invulnTimer = Math.max(p.invulnTimer, 0.28);
          sim.dashSpeed = 930;
          p.squashX = 1.28;
          p.squashY = 0.76;
          soundEngine.playSfx('dash');
        } else if (hero.id === 'vanguard') {
          p.slashTimer = 0.18;
          p.slashCooldown = Math.max(p.slashCooldown, 0.24);
          soundEngine.playSfx('slash');
          if (inCombat) {
            handleMonsterHit(evaluatePlayerSlash(p, sim.monster, p.aimAngle, 0, hero.damage * 2, true));
          }
        } else {
          castBolt(ARCANE_BLAST_DAMAGE, 850, 1.2);
        }
        sim.abilityCooldown = hero.cooldown;
        spawnBurst(p.x, p.y, hero.color, 14, 150);
        if (sim.monster.phase !== 'ko' || !inCombat) showToast(hero.ability, 'good');
      } else if (k === 'e') {
        tryInteract();
      } else if (k === ' ' || k === 'shift') {
        const sim = simRef.current;
        if (sim.player.dashCooldown <= 0 && sim.player.dashTimer <= 0) {
          let dx = 0;
          let dy = 0;
          if (keys.has('w') || keys.has('arrowup')) dy -= 1;
          if (keys.has('s') || keys.has('arrowdown')) dy += 1;
          if (keys.has('a') || keys.has('arrowleft')) dx -= 1;
          if (keys.has('d') || keys.has('arrowright')) dx += 1;
          if (dx === 0 && dy === 0) {
            dx = Math.cos(sim.player.aimAngle);
            dy = Math.sin(sim.player.aimAngle);
          }
          const len = Math.hypot(dx, dy) || 1;
          sim.player.dashDirX = dx / len;
          sim.player.dashDirY = dy / len;
          sim.dashSpeed = 560;
          sim.player.dashTimer = 0.16;
          sim.player.dashCooldown = 0.8;
          sim.player.invulnTimer = Math.max(sim.player.invulnTimer, 0.24);
          sim.player.squashX = 1.25;
          sim.player.squashY = 0.78;
          spawnBurst(sim.player.x, sim.player.y, '#22d3ee', 8, 120);
          soundEngine.playSfx('dash');
        }
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      keys.delete(e.key.toLowerCase());
    };

    const onBlur = () => {
      keys.clear();
    };

    const onMouseMove = (e: MouseEvent) => {
      const pt = updateAimFromPointer(e.clientX, e.clientY);
      if (pt) {
        simRef.current.aimX = pt.x;
        simRef.current.aimY = pt.y;
        simRef.current.player.aimAngle = Math.atan2(
          pt.y - simRef.current.player.y,
          pt.x - simRef.current.player.x
        );
      }
    };

    const onMouseDown = (e: MouseEvent) => {
      if (e.button !== 0) return;
      const pt = updateAimFromPointer(e.clientX, e.clientY);
      const ax = pt ? pt.x : simRef.current.aimX;
      const ay = pt ? pt.y : simRef.current.aimY;
      simRef.current.aimX = ax;
      simRef.current.aimY = ay;
      handleLeftClickAction(ax, ay);
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('blur', onBlur);
    renderer.domElement.addEventListener('mousemove', onMouseMove);
    renderer.domElement.addEventListener('mousedown', onMouseDown);

    const handleResize = () => {
      const w = mountEl.clientWidth;
      const h = mountEl.clientHeight;
      if (w > 0 && h > 0) {
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
      }
    };

    const ro = new ResizeObserver(handleResize);
    ro.observe(mountEl);

    function afterDraw(cb: () => void) {
      const gl = renderer.getContext() as WebGL2RenderingContext;
      const sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      const poll = () => {
        if (disposed) {
          if (sync) gl.deleteSync(sync);
          return;
        }
        const state = sync && gl.getSyncParameter(sync, gl.SYNC_STATUS);
        if (state === gl.UNSIGNALED) {
          frameId = window.setTimeout(poll, 5);
        } else {
          if (sync) gl.deleteSync(sync);
          frameId = window.setTimeout(cb, 80);
        }
      };
      frameId = window.setTimeout(poll, 5);
    }

    const tick = () => {
      if (disposed) return;

      const now = performance.now();
      const rawDt = (now - lastTs) / 1000;
      lastTs = now;
      const dt = Math.min(Math.max(rawDt, 0.001), 0.05);

      const sim = simRef.current;
      const { gameState: gs, bossModalOpen: bOpen, dataset: ds, onHudUpdate: emitHud } =
        propsRef.current;

      // The selection screen renders its own preview over the last dungeon frame.
      if (gs === 'character_select') {
        frameId = window.requestAnimationFrame(tick);
        return;
      }

      if (sim.roomVisualDirty) {
        rebuildRoomVisuals();
      }

      sim.beatTime += dt * (128 / 60);
      const beatPhase = sim.beatTime % 1;
      const activeQ = ds.questions[sim.roomIndex] ?? ds.questions[0];

      if (gs === 'intro') {
        for (const pt of sim.particles) {
          if (!pt.active) continue;
          pt.x += pt.vx * dt;
          pt.y += pt.vy * dt;
          pt.vx *= 0.94;
          pt.vy *= 0.94;
          pt.life -= dt;
          if (pt.life <= 0) pt.active = false;
        }
      } else if (gs === 'playing' && !bOpen && !sim.runEnded) {
        if (sim.shakeTrauma > 0) {
          sim.shakeTrauma = Math.max(0, sim.shakeTrauma - dt * 2.2);
        }

        if (sim.bossCutsceneActive) {
          const bossElapsedMs = now - sim.bossCutsceneStartMs;
          if (bossElapsedMs >= 900 && !sim.bossCutsceneSlamPlayed) {
            sim.bossCutsceneSlamPlayed = true;
            soundEngine.playSfx('slam');
            sim.shakeTrauma = 0.55;
            spawnBurst(sim.boss.x, sim.boss.y, '#fde047', 26, 250);
          }
          if (bossElapsedMs >= 2000) {
            sim.bossCutsceneActive = false;
            propsRef.current.onBossCutsceneChange?.(false);
            propsRef.current.onOpenBossModal(sim.boss.hp, sim.boss.roundIndex);
          }
        } else {
          sim.elapsedSeconds += dt;
          if (sim.toastTimer > 0) sim.toastTimer = Math.max(0, sim.toastTimer - dt);
          if (sim.comboTimer > 0) {
            sim.comboTimer -= dt;
            if (sim.comboTimer <= 0) sim.combo = 0;
          }

          if (sim.hitstopTimer > 0) {
            sim.hitstopTimer = Math.max(0, sim.hitstopTimer - dt);
          } else {
          const p = sim.player;
          sim.abilityCooldown = Math.max(0, sim.abilityCooldown - dt);
          if (p.dashCooldown > 0) p.dashCooldown = Math.max(0, p.dashCooldown - dt);
          if (p.invulnTimer > 0) p.invulnTimer = Math.max(0, p.invulnTimer - dt);
          if (p.slashTimer > 0) p.slashTimer = Math.max(0, p.slashTimer - dt);
          if (p.slashCooldown > 0) p.slashCooldown = Math.max(0, p.slashCooldown - dt);
          if (p.hurtFlashTimer > 0) p.hurtFlashTimer = Math.max(0, p.hurtFlashTimer - dt);
          p.squashX += (1 - p.squashX) * Math.min(1, dt * 14);
          p.squashY += (1 - p.squashY) * Math.min(1, dt * 14);

          if (p.dashTimer > 0) {
            p.dashTimer = Math.max(0, p.dashTimer - dt);
            p.vx = p.dashDirX * sim.dashSpeed;
            p.vy = p.dashDirY * sim.dashSpeed;
          } else {
            let mx = 0;
            let my = 0;
            if (keys.has('w') || keys.has('arrowup')) my -= 1;
            if (keys.has('s') || keys.has('arrowdown')) my += 1;
            if (keys.has('a') || keys.has('arrowleft')) mx -= 1;
            if (keys.has('d') || keys.has('arrowright')) mx += 1;
            const len = Math.hypot(mx, my);
            const moveSpeed = propsRef.current.hero.speed;
            if (len > 0) {
              p.vx = (mx / len) * moveSpeed;
              p.vy = (my / len) * moveSpeed;
              p.walkDistance += moveSpeed * dt;
            } else {
              p.vx *= Math.pow(0.001, dt);
              p.vy *= Math.pow(0.001, dt);
            }
          }

          p.x += p.vx * dt;
          p.y += p.vy * dt;
          clampPlayerToArena(p);

          if (activeQ) {
            enforceRoomBarriers(p, activeQ.room_type, sim.roomCleared);
          }

          for (let i = sim.spells.length - 1; i >= 0; i--) {
            const bolt = sim.spells[i];
            const originX = bolt.x;
            const originY = bolt.y;
            const travelTime = Math.min(dt, bolt.life);
            bolt.x += bolt.vx * travelTime;
            bolt.y += bolt.vy * travelTime;
            bolt.life -= travelTime;
            const speedSquared = bolt.vx ** 2 + bolt.vy ** 2;
            const overlaps = (x: number, y: number, radius: number) => {
              const contactTime = Math.max(0, Math.min(travelTime,
                ((x - originX) * bolt.vx + (y - originY) * bolt.vy) / speedSquared,
              ));
              return Math.hypot(x - originX - bolt.vx * contactTime, y - originY - bolt.vy * contactTime) <= radius + 10;
            };

            let hit = false;
            if (activeQ?.room_type === 'monster_arena') {
              const enemy = sim.monster;
              hit = !enemy.defeated && enemy.phase !== 'ko' && overlaps(enemy.x, enemy.y, enemy.radius);
              if (hit) handleMonsterHit(applyMonsterHit(enemy, p.x, p.y, bolt.damage));
            } else if (activeQ?.room_type === 'archers_trial' && !sim.roomCleared) {
              const target = sim.targets.find((t) => overlaps(t.x, t.y, t.radius));
              if (target) {
                hitTrialTarget(target, activeQ);
                hit = true;
              }
            }

            if (hit || bolt.life <= 0 || bolt.x < WALL_PAD || bolt.x > ARENA_W - WALL_PAD ||
              bolt.y < WALL_PAD || bolt.y > ARENA_H - WALL_PAD) sim.spells.splice(i, 1);
          }

          // Room-specific simulation updates
          if (activeQ?.room_type === 'monster_arena') {
            const mRes = stepRoom1Monster(sim.monster, p, sim.orb, dt);
            if (mRes.telegraphStarted) soundEngine.playSfx('telegraph');
            if (mRes.attackTriggered === 'lunge') soundEngine.playSfx('lunge');
            else if (mRes.attackTriggered === 'slam') {
              soundEngine.playSfx('slam');
              sim.shakeTrauma = Math.min(1, sim.shakeTrauma + 0.4);
            }
            if (mRes.playerDamaged > 0) {
              damagePlayer(mRes.playerDamaged, 'Hit by the Arena Beast! Use Space to Dash.');
            }

            if (sim.orb.active && Math.hypot(p.x - sim.orb.x, p.y - sim.orb.y) < 38) {
              sim.orb.active = false;
              p.carryingOrb = true;
              soundEngine.playSfx('pickup');
              spawnBurst(p.x, p.y, '#fde047', 14, 160);
              showToast('Orb collected! Walk into the matching Answer Hole!', 'good');
            }

            for (const hole of sim.holes) {
              if (hole.flashTimer > 0) hole.flashTimer = Math.max(0, hole.flashTimer - dt);
              if (p.carryingOrb && Math.hypot(p.x - hole.x, p.y - hole.y) < hole.radius + 12) {
                p.carryingOrb = false;
                if (hole.correct) {
                  hole.solved = true;
                  sim.roomCleared = true;
                  sim.roomsCleared += 1;
                  sim.score += 150;
                  p.hp = Math.min(p.maxHp, p.hp + 10);
                  soundEngine.playSfx('correct');
                  spawnBurst(hole.x, hole.y, '#4ade80', 22, 220);
                  spawnPopup(hole.x, hole.y - 30, '+150 SCORE!', '#4ade80', 1.25);
                  showToast(`Match verified! ${activeQ.explanation} Enter the North Door!`, 'good');
                } else {
                  hole.flashTimer = 0.5;
                  sim.orb.active = true;
                  sim.orb.x = ARENA_W / 2;
                  sim.orb.y = ARENA_H / 2 + 20;
                  soundEngine.playSfx('wrong');
                  damagePlayer(15, 'Wrong hole! Grab the orb and match again.');
                }
              }
            }
          } else if (activeQ?.room_type === 'ancient_trial' && !sim.roomCleared) {
            if (sim.plateResetTimer > 0) {
              sim.plateResetTimer -= dt;
              if (sim.plateResetTimer <= 0) {
                for (const pl of sim.plates) {
                  pl.activated = false;
                  pl.errorFlash = 0;
                }
                sim.sequenceProgress = 0;
              }
            } else {
              for (const pl of sim.plates) {
                if (pl.errorFlash > 0) pl.errorFlash = Math.max(0, pl.errorFlash - dt);
                if (
                  !pl.activated &&
                  Math.abs(p.x - pl.x) < pl.size * 0.45 &&
                  Math.abs(p.y - pl.y) < pl.size * 0.45
                ) {
                  const expected = sim.expectedSequence[sim.sequenceProgress]?.toLowerCase() ?? '';
                  if (pl.label.toLowerCase() === expected) {
                    pl.activated = true;
                    soundEngine.playSfx('rune', sim.sequenceProgress);
                    spawnBurst(pl.x, pl.y, '#4ade80', 12, 140);
                    sim.sequenceProgress += 1;
                    if (sim.sequenceProgress >= sim.expectedSequence.length) {
                      sim.roomCleared = true;
                      sim.roomsCleared += 1;
                      sim.score += 140;
                      p.hp = Math.min(p.maxHp, p.hp + 10);
                      soundEngine.playSfx('correct');
                      spawnPopup(pl.x, pl.y - 36, 'RUNES ALIGNED!', '#4ade80', 1.25);
                      showToast(`Sequence solved! ${activeQ.explanation} Head north!`, 'good');
                    } else {
                      showToast(
                        `Rune ${sim.sequenceProgress}/${sim.expectedSequence.length} lit!`,
                        'good'
                      );
                    }
                  } else {
                    pl.errorFlash = 0.55;
                    sim.plateResetTimer = 0.55;
                    soundEngine.playSfx('wrong');
                    damagePlayer(10, 'Wrong sequence order! Runes reset.');
                  }
                }
              }
            }
          } else if (activeQ?.room_type === 'archers_trial') {
            for (const t of sim.targets) {
              t.phase += dt * t.speed;
              t.x = t.baseX + Math.sin(t.phase) * 34;
              if (t.flashTimer > 0) t.flashTimer = Math.max(0, t.flashTimer - dt);
            }
            for (const arr of sim.arrows) {
              if (!arr.active) continue;
              arr.x += arr.vx * dt;
              arr.y += arr.vy * dt;
              arr.life -= dt;
              if (
                arr.life <= 0 ||
                arr.x < WALL_PAD ||
                arr.x > ARENA_W - WALL_PAD ||
                arr.y < WALL_PAD ||
                arr.y > ARENA_H - WALL_PAD
              ) {
                arr.active = false;
                continue;
              }
              if (!sim.roomCleared) {
                for (const t of sim.targets) {
                  if (Math.hypot(arr.x - t.x, arr.y - t.y) <= t.radius + 12) {
                    arr.active = false;
                    hitTrialTarget(t, activeQ);
                    break;
                  }
                }
              }
            }
          } else if (activeQ?.room_type === 'boss_chamber') {
            if (sim.boss.hurtFlashTimer > 0) {
              sim.boss.hurtFlashTimer = Math.max(0, sim.boss.hurtFlashTimer - dt);
            }
            if (
              sim.boss.portalActive &&
              Math.hypot(p.x - sim.boss.portalX, p.y - sim.boss.portalY) < 46
            ) {
              sim.runEnded = true;
              soundEngine.playSfx('victory');
              propsRef.current.onFinishRun({
                score: sim.score,
                bestScore: Math.max(propsRef.current.bestScore, sim.score),
                combo: sim.combo,
                roomsCleared: sim.roomsCleared,
                totalRooms: ds.questions.length,
                damageTaken: sim.damageTaken,
                elapsedSeconds: sim.elapsedSeconds,
                victory: true,
                filename: ds.filename,
              });
            }
          }

          if (
            activeQ?.room_type !== 'boss_chamber' &&
            isPlayerAtNorthDoor(p, sim.roomCleared) &&
            sim.roomIndex < ds.questions.length - 1
          ) {
            setupRoomRef.current(sim.roomIndex + 1);
          }
        }
        }

        // Update pooled particles & popups
        for (const pt of sim.particles) {
          if (!pt.active) continue;
          pt.x += pt.vx * dt;
          pt.y += pt.vy * dt;
          pt.vx *= 0.94;
          pt.vy *= 0.94;
          pt.life -= dt;
          if (pt.life <= 0) pt.active = false;
        }
        for (const f of sim.popups) {
          if (!f.active) continue;
          f.y += f.vy * dt;
          f.life -= dt;
          if (f.life <= 0) f.active = false;
        }
      }

      // Sync 3D Scene Transforms from Simulation State
      const elapsedSec = now * 0.001;
      dungeonShell.updateDoorVisual(sim.roomCleared, elapsedSec, beatPhase);

      const { hero } = propsRef.current;
      if (appearance !== hero) {
        player3D.setHeroAppearance(hero);
        appearance = hero;
      }

      const inDungeon = gs !== 'title';
      let spellMeshIndex = 0;
      if (inDungeon) {
        for (const bolt of sim.spells) {
          let mesh = spellGroup.children[spellMeshIndex++];
          if (!mesh) {
            mesh = new THREE.Mesh(spellGeometry, spellMaterial);
            spellGroup.add(mesh);
          }
          mesh.visible = true;
          mesh.position.set(simToWorldX(bolt.x), 1.15, simToWorldZ(bolt.y));
          mesh.scale.setScalar(bolt.damage === ARCANE_BLAST_DAMAGE ? 1.8 : 1);
        }
      }
      for (let i = spellMeshIndex; i < spellGroup.children.length; i++) {
        spellGroup.children[i].visible = false;
      }

      if (!inDungeon) {
        // Title Screen 3D Stage Showcase: Hero vs Horned Beast inside 3D Purple Dungeon
        roomPropsGroup.visible = false;
        player3D.sync({
          x: simToWorldX(210),
          z: simToWorldZ(355),
          aimAngle: -0.1,
          walkDist: 0,
          slashTimer: 0,
          hurtFlash: 0,
          invulnTimer: 0,
          carryingOrb: false,
          squashX: 1,
          squashY: 1,
          beatPhase,
          useBow: false,
        });
        monster3D.sync({
          x: simToWorldX(750),
          z: simToWorldZ(335),
          playerX: simToWorldX(210),
          playerZ: simToWorldZ(355),
          walkCycle: elapsedSec * 1.4,
          phase: 'chase',
          phaseTimer: 0,
          enraged: false,
          hurtFlash: 0,
          slamRadiusWorld: 0,
          lungeDirX: -1,
          lungeDirZ: 0,
          koTimer: 0,
          defeated: false,
          beatPhase,
        });
        boss3D.root.visible = false;
        orb3D.visible = false;
        reticleMesh.visible = false;

        // Smooth scenic orbital camera flyover on Title Screen
        const orbitX = Math.sin(elapsedSec * 0.35) * 4.2;
        const orbitZ = 10.6 + Math.cos(elapsedSec * 0.25) * 1.2;
        _desiredCamPos.set(orbitX, 8.2, orbitZ);
        camera.position.lerp(_desiredCamPos, 1 - Math.exp(-3 * dt));
        _lookTarget.set(0, 1.35, 0.2);
        camera.lookAt(_lookTarget);
      } else {
        // Gameplay 3D Sync
        roomPropsGroup.visible = true;
        const pxW = simToWorldX(sim.player.x);
        const pzW = simToWorldZ(sim.player.y);
        player3D.sync({
          x: pxW,
          z: pzW,
          aimAngle: sim.player.aimAngle,
          walkDist: sim.player.walkDistance,
          slashTimer: sim.player.slashTimer,
          hurtFlash: sim.player.hurtFlashTimer,
          invulnTimer: sim.player.invulnTimer,
          carryingOrb: sim.player.carryingOrb,
          squashX: sim.player.squashX,
          squashY: sim.player.squashY,
          beatPhase,
          useBow: activeQ?.room_type === 'archers_trial' && sim.player.slashTimer <= 0,
        });

        reticleMesh.visible = gs === 'playing' && !bOpen && !sim.bossCutsceneActive;
        if (reticleMesh.visible) {
          reticleMesh.position.set(simToWorldX(sim.aimX), 0.04, simToWorldZ(sim.aimY));
          reticleMesh.rotation.z = elapsedSec * 2.5;
        }

        if (activeQ?.room_type === 'monster_arena') {
          monster3D.sync({
            x: simToWorldX(sim.monster.x),
            z: simToWorldZ(sim.monster.y),
            playerX: pxW,
            playerZ: pzW,
            walkCycle: sim.monster.walkCycle,
            phase: sim.monster.phase,
            phaseTimer: sim.monster.phaseTimer,
            enraged: sim.monster.enraged,
            hurtFlash: sim.monster.hurtFlashTimer,
            slamRadiusWorld: sim.monster.slamRadius * WORLD_SCALE,
            lungeDirX: sim.monster.lungeDirX,
            lungeDirZ: sim.monster.lungeDirY,
            koTimer: sim.monster.koTimer,
            defeated: sim.monster.defeated,
            beatPhase,
          });

          orb3D.visible = sim.orb.active;
          if (sim.orb.active) {
            orb3D.position.set(
              simToWorldX(sim.orb.x),
              Math.sin(elapsedSec * 4) * 0.2,
              simToWorldZ(sim.orb.y)
            );
            orb3D.rotation.y = elapsedSec * 2.2;
          }

          for (let i = 0; i < holeProps.length; i++) {
            const h = sim.holes[i];
            const prop = holeProps[i];
            if (!h || !prop) continue;
            if (h.solved) {
              prop.ringMat.color.setHex(0x4ade80);
              prop.ringMat.emissive.setHex(0x4ade80);
              prop.coreMat.emissive.setHex(0x22c55e);
            } else if (h.flashTimer > 0) {
              prop.ringMat.color.setHex(0xef4444);
              prop.ringMat.emissive.setHex(0xef4444);
            } else {
              prop.ringMat.color.setHex(sim.player.carryingOrb ? 0xfde047 : 0x22d3ee);
              prop.ringMat.emissive.setHex(sim.player.carryingOrb ? 0xfacc15 : 0x22d3ee);
            }
          }
        } else if (activeQ?.room_type === 'treasure_chamber') {
          for (let i = 0; i < chestProps.length; i++) {
            const c = sim.chests[i];
            const prop = chestProps[i];
            if (!c || !prop) continue;
            const targetLid = c.opened ? -1.35 : 0;
            prop.lidPivot.rotation.x += (targetLid - prop.lidPivot.rotation.x) * Math.min(1, dt * 10);
            prop.gemMesh.visible = c.opened && c.isCorrect;
            if (prop.gemMesh.visible) {
              prop.gemMesh.rotation.y = elapsedSec * 3;
            }
            if (c.trapped) {
              prop.bodyMat.color.setHex(0x991b1b);
            }
          }
        } else if (activeQ?.room_type === 'ancient_trial') {
          for (let i = 0; i < plateProps.length; i++) {
            const pl = sim.plates[i];
            const prop = plateProps[i];
            if (!pl || !prop) continue;
            if (pl.errorFlash > 0) {
              prop.slabMat.color.setHex(0xb91c1c);
              prop.glyphMat.color.setHex(0xef4444);
              prop.glyphMat.emissive.setHex(0xef4444);
            } else if (pl.activated) {
              prop.slabMat.color.setHex(0x15803d);
              prop.glyphMat.color.setHex(0x4ade80);
              prop.glyphMat.emissive.setHex(0x4ade80);
            } else {
              prop.slabMat.color.setHex(0x4c1d95);
              prop.glyphMat.color.setHex(0x22d3ee);
              prop.glyphMat.emissive.setHex(0x22d3ee);
            }
          }
        } else if (activeQ?.room_type === 'archers_trial') {
          if (archersRailMesh) {
            archersRailMesh.visible = !sim.roomCleared;
          }
          for (let i = 0; i < targetProps.length; i++) {
            const t = sim.targets[i];
            const prop = targetProps[i];
            if (!t || !prop) continue;
            prop.group.position.x = simToWorldX(t.x);
            if (t.hitState === 'hit_ok') {
              prop.ringOuterMat.color.setHex(0x4ade80);
              prop.ringOuterMat.emissive.setHex(0x4ade80);
            } else if (t.flashTimer > 0) {
              prop.ringOuterMat.color.setHex(0xef4444);
              prop.ringOuterMat.emissive.setHex(0xef4444);
            } else {
              prop.ringOuterMat.color.setHex(0xfde047);
              prop.ringOuterMat.emissive.setHex(0xfacc15);
            }
          }

          // Sync 3D flying arrows
          while (arrowMeshes.length < sim.arrows.length) {
            const am = createArrowMesh3D();
            arrowsGroup.add(am);
            arrowMeshes.push(am);
          }
          for (let i = 0; i < arrowMeshes.length; i++) {
            const arr = sim.arrows[i];
            const am = arrowMeshes[i];
            if (arr && arr.active) {
              am.visible = true;
              am.position.set(simToWorldX(arr.x), 1.35, simToWorldZ(arr.y));
              am.rotation.y = -arr.angle;
            } else {
              am.visible = false;
            }
          }
        } else if (activeQ?.room_type === 'boss_chamber') {
          boss3D.sync({
            x: simToWorldX(sim.boss.x),
            z: simToWorldZ(sim.boss.y),
            portalX: simToWorldX(sim.boss.portalX),
            portalZ: simToWorldZ(sim.boss.portalY),
            hurtFlash: sim.boss.hurtFlashTimer,
            defeated: sim.boss.defeated,
            portalActive: sim.boss.portalActive,
            elapsed: elapsedSec,
            beatPhase,
          });
        }

        // Smooth Third-Person Chase Camera / Cutscene Camera
        const shakeAmt = sim.shakeTrauma * sim.shakeTrauma * 0.45;
        const sx = (Math.random() - 0.5) * shakeAmt;
        const sy = (Math.random() - 0.5) * shakeAmt;

        if (gs === 'intro') {
          const introT = Math.min(1, Math.max(0, (now - sim.introStartMs) / 1650));
          const easeOut = 1 - Math.pow(1 - introT, 3);
          const startX = -3.2;
          const startY = 16.5;
          const startZ = 18.2;
          const endX = pxW * 0.52;
          const endY = 11.4;
          const endZ = pzW * 0.52 + 10.6;
          camera.position.set(
            startX + (endX - startX) * easeOut,
            startY + (endY - startY) * easeOut,
            startZ + (endZ - startZ) * easeOut
          );
          _lookTarget.set(
            pxW * 0.42 * easeOut,
            1.4 - 0.5 * easeOut,
            (pzW * 0.42 - 1.5) * easeOut
          );
          camera.lookAt(_lookTarget);
        } else if (sim.bossCutsceneActive) {
          const bossT = Math.min(1, Math.max(0, (now - sim.bossCutsceneStartMs) / 2000));
          const bwX = simToWorldX(sim.boss.x);
          const bwZ = simToWorldZ(sim.boss.y);
          _desiredCamPos.set(
            bwX + Math.sin(bossT * Math.PI) * 1.6 + sx,
            4.6 - bossT * 0.6 + sy,
            bwZ + 6.9 - bossT * 1.2
          );
          _lookTarget.set(bwX, 1.9, bwZ);
          camera.position.lerp(_desiredCamPos, 1 - Math.exp(-5.5 * dt));
          camera.lookAt(_lookTarget);
        } else {
          _desiredCamPos.set(pxW * 0.52 + sx, 11.4 + sy, pzW * 0.52 + 10.6);
          _lookTarget.set(pxW * 0.42, 0.9, pzW * 0.42 - 1.5);

          if (sim.camSnapRequested) {
            camera.position.copy(_desiredCamPos);
            sim.camSnapRequested = false;
          } else {
            const dampAlpha = 1 - Math.exp(-7.5 * dt);
            camera.position.lerp(_desiredCamPos, dampAlpha);
          }
          camera.lookAt(_lookTarget);
        }
      }

      // Sync InstancedMesh burst particles
      for (let i = 0; i < PARTICLE_POOL_SIZE; i++) {
        const pt = sim.particles[i];
        if (pt.active) {
          const alpha = Math.max(0.05, pt.life / pt.maxLife);
          const wx = simToWorldX(pt.x);
          const wz = simToWorldZ(pt.y);
          _dummyObj.position.set(wx, 0.7 + (1 - alpha) * 1.1, wz);
          _dummyObj.rotation.set(pt.life * 6, pt.life * 9, 0);
          _dummyObj.scale.setScalar((pt.size / 6) * alpha);
          _dummyObj.updateMatrix();
          particleInstanced.setMatrixAt(i, _dummyObj.matrix);
          particleInstanced.setColorAt(i, _tmpColor.set(pt.color));
        } else {
          _dummyObj.scale.setScalar(0);
          _dummyObj.updateMatrix();
          particleInstanced.setMatrixAt(i, _dummyObj.matrix);
        }
      }
      particleInstanced.instanceMatrix.needsUpdate = true;
      if (particleInstanced.instanceColor) particleInstanced.instanceColor.needsUpdate = true;

      // Sync 3D floating popup sprites
      for (let i = 0; i < POPUP_POOL_SIZE; i++) {
        const f = sim.popups[i];
        const slot = popupSprites[i];
        if (f.active) {
          slot.sprite.visible = true;
          const progress = 1 - f.life / f.maxLife;
          slot.sprite.position.set(
            simToWorldX(f.x),
            2.1 + progress * 1.5,
            simToWorldZ(f.y)
          );
          const mat = slot.sprite.material as THREE.SpriteMaterial;
          mat.opacity = Math.min(1, f.life / 0.25);
          const key = `${f.text}|${f.color}`;
          if (slot.lastText !== key) {
            slot.lastText = key;
            if (mat.map) mat.map.dispose();
            mat.map = createPopupSpriteTexture(f.text, f.color);
            mat.needsUpdate = true;
          }
          slot.sprite.scale.set(2.3 * f.scale, 0.65 * f.scale, 1);
        } else {
          slot.sprite.visible = false;
        }
      }

      // Emit discrete HUD updates without 60Hz React churn
      if (gs === 'playing') {
        const hudQ = ds.questions[sim.roomIndex] ?? ds.questions[0];
        const hpInt = Math.round(sim.player.hp);
        const scoreInt = Math.round(sim.score);
        const enemyHpInt = hudQ.room_type === 'monster_arena' ? sim.monster.hp : 0;
        const dashReady = sim.player.dashCooldown <= 0;
        const abilityReady = sim.abilityCooldown <= 0;
        const activeToast = sim.toastTimer > 0 ? sim.toastText : '';
        const hudKey = `${hpInt}|${scoreInt}|${sim.combo}|${sim.roomIndex}|${hudQ.id}|${sim.roomCleared}|${sim.player.carryingOrb}|${enemyHpInt}|${sim.monster.enraged}|${dashReady}|${abilityReady}|${activeToast}|${bOpen}`;
        if (hudKey !== sim.lastHudKey) {
          sim.lastHudKey = hudKey;
          emitHud({
            hp: hpInt,
            maxHp: sim.player.maxHp,
            score: scoreInt,
            combo: sim.combo,
            roomIndex: sim.roomIndex,
            totalRooms: ds.questions.length,
            roomType: hudQ.room_type,
            roomTitle: getRoomTitle(hudQ, sim.roomIndex),
            prompt: hudQ.prompt,
            roomCleared: sim.roomCleared,
            carryingOrb: sim.player.carryingOrb,
            enemyHp: enemyHpInt,
            enemyMaxHp: hudQ.room_type === 'monster_arena' ? sim.monster.maxHp : 0,
            enemyEnraged: sim.monster.enraged,
            dashReady,
            abilityReady,
            dashCooldownRatio: dashReady ? 1 : 0,
            toastText: activeToast,
            toastTone: sim.toastTone,
            elapsedSeconds: sim.elapsedSeconds,
            bossPromptActive: bOpen,
          });
        }
      }

      const nearbyChest = gs === 'playing' && !bOpen && !sim.roomCleared &&
        activeQ?.room_type === 'treasure_chamber'
        ? findNearbyChest(sim.player, sim.chests)
        : null;
      if (nearbyChest !== activeChest) {
        activeChest = nearbyChest;
        setChestPreview(nearbyChest ? { chest: nearbyChest, key: ++chestPreviewKey } : null);
      }

      renderer.render(scene, camera);
      const { clientWidth: width, clientHeight: height } = renderer.domElement;
      for (const { chest, element: popup } of chestPreviewElements.current.values()) {
        chestAnchor.set(simToWorldX(chest.x), 2.5, simToWorldZ(chest.y)).project(camera);
        const visible = chestAnchor.z >= -1 && chestAnchor.z <= 1 &&
          Math.abs(chestAnchor.x) <= 1 && Math.abs(chestAnchor.y) <= 1;
        popup.style.visibility = visible ? 'visible' : 'hidden';
        if (!visible) continue;

        const halfWidth = popup.offsetWidth / 2;
        const x = Math.max(halfWidth + 8, Math.min(width - halfWidth - 8, (chestAnchor.x + 1) * width / 2));
        const y = (1 - chestAnchor.y) * height / 2;
        popup.style.left = `${x}px`;
        popup.style.top = `${y}px`;
      }
      if (isSoftwareGl) {
        afterDraw(tick);
      } else {
        frameId = window.requestAnimationFrame(tick);
      }
    };

    if (isSoftwareGl) {
      frameId = window.setTimeout(tick, 0);
    } else {
      frameId = window.requestAnimationFrame(tick);
    }

    return () => {
      disposed = true;
      window.cancelAnimationFrame(frameId);
      window.clearTimeout(frameId);
      ro.disconnect();
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('blur', onBlur);
      renderer.domElement.removeEventListener('mousemove', onMouseMove);
      renderer.domElement.removeEventListener('mousedown', onMouseDown);
      disposeObject3D(scene);
      if (spellGroup.children.length === 0) {
        spellGeometry.dispose();
        spellMaterial.dispose();
      }
      shadowTex.dispose();
      bumpTex.dispose();
      envRT.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <div className="relative h-full w-full">
      <div
        ref={mountRef}
        data-testid="knowbound-canvas"
        className="h-full w-full cursor-crosshair bg-[#240747]"
      />
      <AnimatePresence>
        {gameState === 'playing' && chestPreview && (
          <motion.div
            key={chestPreview.key}
            ref={(element) => {
              if (element) {
                chestPreviewElements.current.set(chestPreview.key, { chest: chestPreview.chest, element });
              } else {
                chestPreviewElements.current.delete(chestPreview.key);
              }
            }}
            role="status"
            data-testid="chest-answer-popup"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fnf-box-dark absolute z-10 max-h-[38vh] w-max max-w-[min(32rem,calc(100%_-_1rem))] -translate-x-1/2 -translate-y-full overflow-y-auto px-4 py-2 text-center text-[#fde047]"
            style={{ visibility: 'hidden' }}
          >
            <p className="font-cartoon text-lg leading-snug font-bold wrap-anywhere sm:text-xl">
              {chestPreview.chest.label}
            </p>
            <p className="mt-1 text-xs font-extrabold">Press E to open</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
