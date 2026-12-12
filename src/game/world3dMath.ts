import { ARENA_H, ARENA_W, DOOR_HALF_W, DOOR_X, DOOR_Y, WALL_PAD } from './combatLogic';
import { RoomType } from './types';

/**
 * Conversion factor from simulation space (960 x 600) to Three.js world meters.
 * Centered at (0, 0, 0): X spans [-15, +15], Z spans [-9.375, +9.375].
 */
export const WORLD_SCALE = 1 / 32;
export const ARENA_WORLD_W = ARENA_W * WORLD_SCALE; // 30m
export const ARENA_WORLD_D = ARENA_H * WORLD_SCALE; // 18.75m
export const WALL_PAD_WORLD = WALL_PAD * WORLD_SCALE; // 1.75m
export const DOOR_HALF_WORLD = DOOR_HALF_W * WORLD_SCALE;

export function simToWorldX(simX: number): number {
  return (simX - ARENA_W * 0.5) * WORLD_SCALE;
}

export function simToWorldZ(simY: number): number {
  return (simY - ARENA_H * 0.5) * WORLD_SCALE;
}

export function worldToSimX(worldX: number): number {
  return worldX / WORLD_SCALE + ARENA_W * 0.5;
}

export function worldToSimY(worldZ: number): number {
  return worldZ / WORLD_SCALE + ARENA_H * 0.5;
}

export const DOOR_WORLD_X = simToWorldX(DOOR_X);
export const DOOR_WORLD_Z = simToWorldZ(DOOR_Y);

export interface RoomPalette3D {
  tileA: string;
  tileB: string;
  accentHex: number;
  wallHex: number;
  fogHex: number;
}

export const ROOM_PALETTES_3D: Record<RoomType, RoomPalette3D> = {
  monster_arena: {
    tileA: '#4c1d95',
    tileB: '#5b21b6',
    accentHex: 0xec4899,
    wallHex: 0x2e1065,
    fogHex: 0x240747,
  },
  treasure_chamber: {
    tileA: '#581c87',
    tileB: '#6b21a8',
    accentHex: 0xfacc15,
    wallHex: 0x3b0764,
    fogHex: 0x27084d,
  },
  ancient_trial: {
    tileA: '#3b0764',
    tileB: '#4c1d95',
    accentHex: 0x22d3ee,
    wallHex: 0x240747,
    fogHex: 0x1e083a,
  },
  archers_trial: {
    tileA: '#431470',
    tileB: '#581c87',
    accentHex: 0x38bdf8,
    wallHex: 0x2e1065,
    fogHex: 0x220846,
  },
  boss_chamber: {
    tileA: '#310a5d',
    tileB: '#4a0e78',
    accentHex: 0xf43f5e,
    wallHex: 0x1e0538,
    fogHex: 0x1b0536,
  },
};
