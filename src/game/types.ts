export type RoomType =
  | 'monster_arena'
  | 'treasure_chamber'
  | 'ancient_trial'
  | 'archers_trial'
  | 'boss_chamber';

export type GameState = 'title' | 'character_select' | 'intro' | 'playing' | 'paused' | 'gameover';

export interface BossRound {
  prompt: string;
  choices: string[];
  answer: string;
  explanation: string;
}

export interface QuestionItem {
  id: string;
  index: number;
  room_type: RoomType;
  topic: string;
  prompt: string;
  choices: string[];
  answer: string | string[];
  sequence_steps?: string[];
  boss_rounds?: BossRound[];
  explanation: string;
  source_excerpt: string;
}

export interface DungeonDataset {
  filename: string;
  seed: number;
  questions: QuestionItem[];
}

export type EnemyPhase =
  | 'chase'
  | 'telegraph_lunge'
  | 'lunge'
  | 'telegraph_slam'
  | 'slam'
  | 'recover'
  | 'ko';

export interface PlayerEntity {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  hp: number;
  maxHp: number;
  facingX: number;
  facingY: number;
  aimAngle: number;
  walkDistance: number;
  dashTimer: number;
  dashCooldown: number;
  dashDirX: number;
  dashDirY: number;
  invulnTimer: number;
  slashTimer: number;
  slashCooldown: number;
  slashAngle: number;
  hurtFlashTimer: number;
  carryingOrb: boolean;
  squashX: number;
  squashY: number;
}

export interface MonsterEntity {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  hp: number;
  maxHp: number;
  phase: EnemyPhase;
  phaseTimer: number;
  attackCooldown: number;
  lungeDirX: number;
  lungeDirY: number;
  lungeHitDealt: boolean;
  slamHitDealt: boolean;
  slamRadius: number;
  enraged: boolean;
  hurtFlashTimer: number;
  walkCycle: number;
  facingX: number;
  koTimer: number;
  defeated: boolean;
}

export interface OrbEntity {
  active: boolean;
  x: number;
  y: number;
  radius: number;
  bobPhase: number;
}

export interface HoleEntity {
  id: number;
  x: number;
  y: number;
  radius: number;
  label: string;
  correct: boolean;
  solved: boolean;
  flashTimer: number;
}

export interface ChestEntity {
  id: number;
  x: number;
  y: number;
  width: number;
  height: number;
  label: string;
  isCorrect: boolean;
  opened: boolean;
  trapped: boolean;
  openAnim: number;
}

export interface PlateEntity {
  id: number;
  x: number;
  y: number;
  size: number;
  label: string;
  activated: boolean;
  stepOrder: number;
  errorFlash: number;
}

export interface TargetEntity {
  id: number;
  baseX: number;
  x: number;
  y: number;
  radius: number;
  label: string;
  isCorrect: boolean;
  phase: number;
  speed: number;
  hitState: 'idle' | 'hit_ok' | 'hit_bad';
  flashTimer: number;
}

export interface ArrowEntity {
  x: number;
  y: number;
  vx: number;
  vy: number;
  angle: number;
  life: number;
  active: boolean;
}

export interface Particle {
  active: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  color: string;
  life: number;
  maxLife: number;
}

export interface FloatingText {
  active: boolean;
  x: number;
  y: number;
  vy: number;
  text: string;
  color: string;
  life: number;
  maxLife: number;
  scale: number;
}

export interface BossState {
  x: number;
  y: number;
  radius: number;
  hp: number;
  maxHp: number;
  roundIndex: number;
  hurtFlashTimer: number;
  defeated: boolean;
  introPlayed: boolean;
  portalActive: boolean;
  portalX: number;
  portalY: number;
}

export interface RunStats {
  score: number;
  bestScore: number;
  combo: number;
  roomsCleared: number;
  totalRooms: number;
  damageTaken: number;
  elapsedSeconds: number;
  victory: boolean;
  filename: string;
}

export interface HudSnapshot {
  hp: number;
  maxHp: number;
  score: number;
  combo: number;
  roomIndex: number;
  totalRooms: number;
  roomType: RoomType;
  roomTitle: string;
  prompt: string;
  roomCleared: boolean;
  carryingOrb: boolean;
  enemyHp: number;
  enemyMaxHp: number;
  enemyEnraged: boolean;
  dashReady: boolean;
  abilityReady: boolean;
  dashCooldownRatio: number;
  toastText: string;
  toastTone: 'info' | 'good' | 'bad';
  elapsedSeconds: number;
  bossPromptActive: boolean;
}
