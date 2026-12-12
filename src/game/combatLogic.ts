import {
  ChestEntity,
  MonsterEntity,
  OrbEntity,
  PlateEntity,
  PlayerEntity,
  RoomType,
} from './types';

export const ARCHERS_BARRIER_Y = 338;

export const ARENA_W = 960;
export const ARENA_H = 600;
export const WALL_PAD = 56;
export const DOOR_X = ARENA_W / 2;
export const DOOR_Y = WALL_PAD;
export const DOOR_HALF_W = 54;

export function findNearbyChest(
  player: Pick<PlayerEntity, 'x' | 'y'>,
  chests: readonly ChestEntity[],
): ChestEntity | null {
  let nearest: ChestEntity | null = null;
  let nearestDistance = 110;
  for (const chest of chests) {
    if (chest.opened) continue;
    const distance = Math.hypot(player.x - chest.x, player.y - chest.y);
    if (distance < nearestDistance) {
      nearest = chest;
      nearestDistance = distance;
    }
  }
  return nearest;
}

export function layoutRunePlates(sequence: readonly string[], choices: readonly string[]): PlateEntity[] {
  // Retain the shuffled choice order while placing exactly one plate for every step.
  const remaining = new Set(sequence);
  const labels = choices.filter((choice) => remaining.delete(choice));
  labels.push(...remaining);
  if (labels.length === 0) return [];
  if (labels.length > 1 && labels.every((label, index) => label === sequence[index])) {
    const first = labels[0];
    labels.splice(0, 1);
    labels.push(first);
  }

  const columns = Math.min(labels.length, Math.max(5, Math.ceil(Math.sqrt(labels.length * 2))));
  const rows = Math.ceil(labels.length / columns);
  // Leave a walking lane below the plates and keep the outer plates away from the walls.
  const spacingX = Math.min(220, (ARENA_W - 240) / Math.max(1, columns - 1));
  const spacingY = Math.min(120, 240 / Math.max(1, rows - 1));
  const size = Math.min(86, spacingX * 0.72, spacingY * 0.72);

  return labels.map((label, index) => {
    const row = Math.floor(index / columns);
    const inRow = Math.min(columns, labels.length - row * columns);
    const column = index % columns;
    return {
      id: index,
      x: ARENA_W / 2 + (column - (inRow - 1) / 2) * spacingX,
      y: 255 + (row - (rows - 1) / 2) * spacingY,
      size,
      label,
      activated: false,
      stepOrder: index,
      errorFlash: 0,
    };
  });
}

export interface SlashHitResult {
  hit: boolean;
  damage: number;
  defeatedNow: boolean;
  knockX: number;
  knockY: number;
}

export interface EnemyStepResult {
  playerDamaged: number;
  telegraphStarted: 'lunge' | 'slam' | null;
  attackTriggered: 'lunge' | 'slam' | null;
}

export function createInitialPlayer(maxHp = 100): PlayerEntity {
  return {
    x: ARENA_W / 2,
    y: ARENA_H - 110,
    vx: 0,
    vy: 0,
    radius: 22,
    hp: maxHp,
    maxHp,
    facingX: 0,
    facingY: -1,
    aimAngle: -Math.PI / 2,
    walkDistance: 0,
    dashTimer: 0,
    dashCooldown: 0,
    dashDirX: 0,
    dashDirY: -1,
    invulnTimer: 0,
    slashTimer: 0,
    slashCooldown: 0,
    slashAngle: -Math.PI / 2,
    hurtFlashTimer: 0,
    carryingOrb: false,
    squashX: 1,
    squashY: 1,
  };
}

export function createRoom1Monster(): MonsterEntity {
  return {
    x: ARENA_W / 2,
    y: 195,
    vx: 0,
    vy: 0,
    radius: 30,
    hp: 120,
    maxHp: 120,
    phase: 'chase',
    phaseTimer: 0,
    attackCooldown: 2.35,
    lungeDirX: 0,
    lungeDirY: 1,
    lungeHitDealt: false,
    slamHitDealt: false,
    slamRadius: 0,
    enraged: false,
    hurtFlashTimer: 0,
    walkCycle: 0,
    facingX: 1,
    koTimer: 0,
    defeated: false,
  };
}

export function clampPlayerToArena(player: PlayerEntity): void {
  const minX = WALL_PAD + player.radius;
  const maxX = ARENA_W - WALL_PAD - player.radius;
  const minY = WALL_PAD + player.radius;
  const maxY = ARENA_H - WALL_PAD - player.radius;
  player.x = Math.max(minX, Math.min(maxX, player.x));
  player.y = Math.max(minY, Math.min(maxY, player.y));
}

export function clampMonsterToArena(monster: MonsterEntity): void {
  const minX = WALL_PAD + monster.radius;
  const maxX = ARENA_W - WALL_PAD - monster.radius;
  const minY = WALL_PAD + monster.radius;
  const maxY = ARENA_H - WALL_PAD - monster.radius;
  monster.x = Math.max(minX, Math.min(maxX, monster.x));
  monster.y = Math.max(minY, Math.min(maxY, monster.y));
}

export function normalizeAngleDiff(a: number, b: number): number {
  let diff = a - b;
  while (diff > Math.PI) diff -= Math.PI * 2;
  while (diff < -Math.PI) diff += Math.PI * 2;
  return Math.abs(diff);
}

/**
 * Evaluates a player's Left-Click melee slash against the Room 1 Monster.
 * Uses generous directional cone + close proximity overlap so combat feels crisp.
 */
export function evaluatePlayerSlash(
  player: PlayerEntity,
  monster: MonsterEntity,
  aimAngle: number,
  comboCount: number,
  damage = 20,
  heavy = false,
): SlashHitResult {
  if (monster.defeated || monster.phase === 'ko') {
    return { hit: false, damage: 0, defeatedNow: false, knockX: 0, knockY: 0 };
  }

  const dx = monster.x - player.x;
  const dy = monster.y - player.y;
  const dist = Math.hypot(dx, dy);
  const slashRange = (heavy ? 155 : 128) + monster.radius;

  if (dist > slashRange) {
    return { hit: false, damage: 0, defeatedNow: false, knockX: 0, knockY: 0 };
  }

  const angleToEnemy = Math.atan2(dy, dx);
  const angleDiff = normalizeAngleDiff(aimAngle, angleToEnemy);
  // Allow full 360 if touching closely, otherwise a generous 100-degree front arc
  const inCone = heavy || dist < player.radius + monster.radius + 26 || angleDiff <= 0.92;

  if (!inCone) {
    return { hit: false, damage: 0, defeatedNow: false, knockX: 0, knockY: 0 };
  }

  return applyMonsterHit(monster, player.x, player.y, damage + (heavy ? 0 : Math.min(10, comboCount * 2)));
}

export function applyMonsterHit(
  monster: MonsterEntity, sourceX: number, sourceY: number, baseDamage: number
): SlashHitResult {
  if (monster.defeated || monster.phase === 'ko') {
    return { hit: false, damage: 0, defeatedNow: false, knockX: 0, knockY: 0 };
  }
  const dx = monster.x - sourceX;
  const dy = monster.y - sourceY;
  const dist = Math.hypot(dx, dy);
  monster.hp = Math.max(0, monster.hp - baseDamage);
  monster.hurtFlashTimer = 0.09;

  if (monster.hp <= monster.maxHp * 0.5 && !monster.enraged) {
    monster.enraged = true;
  }

  const invDist = dist > 0.001 ? 1 / dist : 1;
  const nx = dx * invDist;
  const ny = dy * invDist;
  // Slightly less knockback during lunge telegraph so player can't trivially stunlock it
  const knockStrength = monster.phase === 'chase' ? 24 : 12;
  monster.x += nx * knockStrength;
  monster.y += ny * knockStrength;
  clampMonsterToArena(monster);

  let defeatedNow = false;
  if (monster.hp <= 0) {
    monster.phase = 'ko';
    monster.koTimer = 0.42;
    defeatedNow = true;
  }

  return {
    hit: true,
    damage: baseDamage,
    defeatedNow,
    knockX: nx,
    knockY: ny,
  };
}

/**
 * Advances the challenging Room 1 Monster AI:
 * - Relentlessly follows the player around the arena
 * - Telegraphs a fast Dash Lunge when at mid-range
 * - Telegraphs a Radial Shockwave Slam when player stays too close
 * - Becomes Enraged below 50% HP (faster movement, shorter cooldowns)
 */
export function stepRoom1Monster(
  monster: MonsterEntity,
  player: PlayerEntity,
  orb: OrbEntity,
  dt: number
): EnemyStepResult {
  const result: EnemyStepResult = {
    playerDamaged: 0,
    telegraphStarted: null,
    attackTriggered: null,
  };

  if (monster.defeated) return result;

  if (monster.hurtFlashTimer > 0) {
    monster.hurtFlashTimer = Math.max(0, monster.hurtFlashTimer - dt);
  }

  if (monster.phase === 'ko') {
    monster.koTimer -= dt;
    if (monster.koTimer <= 0) {
      monster.defeated = true;
      orb.active = true;
      orb.x = monster.x;
      orb.y = monster.y;
      orb.bobPhase = 0;
    }
    return result;
  }

  const dx = player.x - monster.x;
  const dy = player.y - monster.y;
  const dist = Math.hypot(dx, dy);
  const nx = dist > 0.001 ? dx / dist : 0;
  const ny = dist > 0.001 ? dy / dist : 1;
  if (Math.abs(dx) > 4) {
    monster.facingX = dx >= 0 ? 1 : -1;
  }

  const speedMult = monster.enraged ? 1.32 : 1.0;

  if (monster.phase === 'chase') {
    const chaseSpeed = 128 * speedMult;
    monster.vx = nx * chaseSpeed;
    monster.vy = ny * chaseSpeed;
    monster.x += monster.vx * dt;
    monster.y += monster.vy * dt;
    monster.walkCycle += chaseSpeed * dt * 0.06;
    clampMonsterToArena(monster);

    monster.attackCooldown -= dt;

    // Contact bump damage if monster walks directly onto unprotected player
    if (dist < monster.radius + player.radius - 2 && player.invulnTimer <= 0) {
      result.playerDamaged = monster.enraged ? 12 : 9;
      player.invulnTimer = 0.95;
      player.hurtFlashTimer = 0.2;
      player.vx = nx * 240;
      player.vy = ny * 240;
    }

    if (monster.attackCooldown <= 0) {
      if (dist < 115) {
        monster.phase = 'telegraph_slam';
        monster.phaseTimer = monster.enraged ? 0.48 : 0.62;
        monster.slamHitDealt = false;
        monster.slamRadius = 0;
        monster.vx = 0;
        monster.vy = 0;
        result.telegraphStarted = 'slam';
      } else if (dist < 380) {
        monster.phase = 'telegraph_lunge';
        monster.phaseTimer = monster.enraged ? 0.42 : 0.56;
        monster.lungeDirX = nx;
        monster.lungeDirY = ny;
        monster.lungeHitDealt = false;
        monster.vx = 0;
        monster.vy = 0;
        result.telegraphStarted = 'lunge';
      }
    }
  } else if (monster.phase === 'telegraph_lunge') {
    // Track player slightly during early windup, then lock aim in final 0.18s
    if (monster.phaseTimer > 0.18) {
      monster.lungeDirX = nx;
      monster.lungeDirY = ny;
    }
    monster.phaseTimer -= dt;
    if (monster.phaseTimer <= 0) {
      monster.phase = 'lunge';
      monster.phaseTimer = 0.3;
      result.attackTriggered = 'lunge';
    }
  } else if (monster.phase === 'lunge') {
    const lungeSpeed = monster.enraged ? 560 : 460;
    monster.vx = monster.lungeDirX * lungeSpeed;
    monster.vy = monster.lungeDirY * lungeSpeed;
    monster.x += monster.vx * dt;
    monster.y += monster.vy * dt;
    monster.walkCycle += lungeSpeed * dt * 0.04;
    clampMonsterToArena(monster);

    if (
      !monster.lungeHitDealt &&
      dist < monster.radius + player.radius + 6 &&
      player.invulnTimer <= 0
    ) {
      monster.lungeHitDealt = true;
      result.playerDamaged = monster.enraged ? 18 : 14;
      player.invulnTimer = 0.95;
      player.hurtFlashTimer = 0.25;
      player.vx = monster.lungeDirX * 320;
      player.vy = monster.lungeDirY * 320;
    }

    monster.phaseTimer -= dt;
    if (monster.phaseTimer <= 0) {
      monster.phase = 'recover';
      monster.phaseTimer = monster.enraged ? 0.42 : 0.65;
    }
  } else if (monster.phase === 'telegraph_slam') {
    monster.phaseTimer -= dt;
    if (monster.phaseTimer <= 0) {
      monster.phase = 'slam';
      monster.phaseTimer = 0.26;
      monster.slamRadius = 24;
      result.attackTriggered = 'slam';
    }
  } else if (monster.phase === 'slam') {
    monster.slamRadius += 430 * dt;
    const maxSlam = monster.enraged ? 150 : 128;
    if (
      !monster.slamHitDealt &&
      dist <= Math.min(monster.slamRadius, maxSlam) + player.radius * 0.5 &&
      player.invulnTimer <= 0
    ) {
      monster.slamHitDealt = true;
      result.playerDamaged = monster.enraged ? 16 : 12;
      player.invulnTimer = 0.95;
      player.hurtFlashTimer = 0.25;
      player.vx = nx * 290;
      player.vy = ny * 290;
    }
    monster.phaseTimer -= dt;
    if (monster.phaseTimer <= 0) {
      monster.phase = 'recover';
      monster.phaseTimer = monster.enraged ? 0.42 : 0.65;
    }
  } else if (monster.phase === 'recover') {
    monster.phaseTimer -= dt;
    if (monster.phaseTimer <= 0) {
      monster.phase = 'chase';
      monster.attackCooldown = monster.enraged ? 1.15 : 1.75;
    }
  }

  return result;
}

export function enforceRoomBarriers(
  player: PlayerEntity,
  roomType: RoomType,
  roomCleared: boolean
): void {
  if (roomType === 'archers_trial' && !roomCleared && player.y < ARCHERS_BARRIER_Y) {
    player.y = ARCHERS_BARRIER_Y;
  }
}

export function isPlayerAtNorthDoor(player: PlayerEntity, roomCleared: boolean): boolean {
  if (!roomCleared) return false;
  return (
    Math.abs(player.x - DOOR_X) <= DOOR_HALF_W &&
    player.y <= DOOR_Y + player.radius + 18
  );
}
