import {
  ArrowEntity,
  BossState,
  ChestEntity,
  FloatingText,
  HoleEntity,
  MonsterEntity,
  OrbEntity,
  Particle,
  PlateEntity,
  PlayerEntity,
  RoomType,
  TargetEntity,
} from './types';
import { ARENA_H, ARENA_W, DOOR_HALF_W, DOOR_X, DOOR_Y, WALL_PAD } from './combatLogic';

const INK = '#090514';

function drawOutlinedCircle(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  fill: string,
  lineWidth = 4
) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.lineWidth = lineWidth;
  ctx.strokeStyle = INK;
  ctx.stroke();
}

function drawOutlinedRoundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
  fill: string,
  lineWidth = 4
) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.lineWidth = lineWidth;
  ctx.strokeStyle = INK;
  ctx.stroke();
}

export function drawDungeonFloorAndWalls(
  ctx: CanvasRenderingContext2D,
  roomType: RoomType,
  roomCleared: boolean,
  beatPhase: number,
  showDoor = true
) {
  // Deep purple outer backdrop
  ctx.fillStyle = '#1e0836';
  ctx.fillRect(0, 0, ARENA_W, ARENA_H);

  // Room inner floor tint (all within vibrant FNF purple spectrum)
  const floorColors: Record<RoomType, { a: string; b: string; border: string }> = {
    monster_arena: { a: '#4c1d95', b: '#5b21b6', border: '#ec4899' },
    treasure_chamber: { a: '#581c87', b: '#6b21a8', border: '#facc15' },
    ancient_trial: { a: '#3b0764', b: '#4c1d95', border: '#22d3ee' },
    archers_trial: { a: '#431470', b: '#581c87', border: '#38bdf8' },
    boss_chamber: { a: '#310a5d', b: '#4a0e78', border: '#f43f5e' },
  };
  const pal = floorColors[roomType];

  // Outer thick comic frame for arena
  drawOutlinedRoundRect(
    ctx,
    WALL_PAD - 14,
    WALL_PAD - 14,
    ARENA_W - (WALL_PAD - 14) * 2,
    ARENA_H - (WALL_PAD - 14) * 2,
    24,
    '#2e1065',
    6
  );

  // Checkered cartoon dungeon tiles
  const tileSize = 48;
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(
    WALL_PAD,
    WALL_PAD,
    ARENA_W - WALL_PAD * 2,
    ARENA_H - WALL_PAD * 2,
    14
  );
  ctx.clip();

  for (let gx = WALL_PAD; gx < ARENA_W - WALL_PAD; gx += tileSize) {
    for (let gy = WALL_PAD; gy < ARENA_H - WALL_PAD; gy += tileSize) {
      const idx = Math.floor((gx - WALL_PAD) / tileSize) + Math.floor((gy - WALL_PAD) / tileSize);
      ctx.fillStyle = idx % 2 === 0 ? pal.a : pal.b;
      ctx.fillRect(gx, gy, tileSize, tileSize);
      ctx.strokeStyle = 'rgba(9, 5, 20, 0.28)';
      ctx.lineWidth = 2;
      ctx.strokeRect(gx, gy, tileSize, tileSize);
    }
  }

  // Subtle FNF stage spotlight / beat ring in center
  const pulse = 1 + Math.sin(beatPhase * Math.PI * 2) * 0.04;
  ctx.beginPath();
  ctx.arc(ARENA_W / 2, ARENA_H / 2 + 12, 140 * pulse, 0, Math.PI * 2);
  ctx.strokeStyle = pal.border;
  ctx.globalAlpha = 0.28;
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.globalAlpha = 1;

  // Archer's Trial shooting barrier
  if (roomType === 'archers_trial') {
    drawOutlinedRoundRect(ctx, 160, 290, ARENA_W - 320, 24, 10, '#f59e0b', 4);
    ctx.fillStyle = '#fde047';
    ctx.font = '800 13px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('AIM & LEFT CLICK TO SHOOT TARGETS', ARENA_W / 2, 307);
  }

  ctx.restore();

  // Bold inner arena outline
  ctx.beginPath();
  ctx.roundRect(
    WALL_PAD,
    WALL_PAD,
    ARENA_W - WALL_PAD * 2,
    ARENA_H - WALL_PAD * 2,
    14
  );
  ctx.lineWidth = 5;
  ctx.strokeStyle = INK;
  ctx.stroke();

  // North Doorway (Locked vs Unlocked)
  if (showDoor && roomType !== 'boss_chamber') {
    const doorW = DOOR_HALF_W * 2;
    const doorX = DOOR_X - DOOR_HALF_W;
    const doorY = WALL_PAD - 20;
    if (roomCleared) {
      drawOutlinedRoundRect(ctx, doorX, doorY, doorW, 30, 10, '#4ade80', 4);
      ctx.fillStyle = '#090514';
      ctx.font = '900 14px Fredoka, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('NEXT ROOM ▲', DOOR_X, doorY + 20);
    } else {
      drawOutlinedRoundRect(ctx, doorX, doorY, doorW, 28, 10, '#ef4444', 4);
      ctx.fillStyle = '#fde047';
      ctx.font = '900 13px Fredoka, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('LOCKED', DOOR_X, doorY + 19);
    }
  }
}

export function drawPlayerSprite(
  ctx: CanvasRenderingContext2D,
  player: PlayerEntity,
  beatPhase: number,
  aimWorldX: number,
  aimWorldY: number,
  showAimReticle = true
) {
  ctx.save();
  ctx.translate(player.x, player.y);

  // Ground shadow
  ctx.beginPath();
  ctx.ellipse(0, 18, 22, 9, 0, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(9, 5, 20, 0.55)';
  ctx.fill();

  // Dash afterimage ring
  if (player.dashTimer > 0) {
    ctx.beginPath();
    ctx.arc(0, 0, 30, 0, Math.PI * 2);
    ctx.strokeStyle = '#22d3ee';
    ctx.lineWidth = 4;
    ctx.stroke();
  }

  // Invulnerability blink
  if (player.invulnTimer > 0 && Math.floor(player.invulnTimer * 18) % 2 === 0 && player.dashTimer <= 0) {
    ctx.globalAlpha = 0.6;
  }

  const speed = Math.hypot(player.vx, player.vy);
  const isMoving = speed > 15;
  const stride = isMoving ? Math.sin(player.walkDistance * 0.14) : 0;
  const beatBob = Math.abs(Math.sin(beatPhase * Math.PI * 2)) * (isMoving ? 2.5 : 4.5);
  const flip = aimWorldX >= player.x ? 1 : -1;

  // Slash smear arc when attacking
  if (player.slashTimer > 0) {
    const progress = 1 - player.slashTimer / 0.18;
    ctx.save();
    ctx.rotate(player.slashAngle);
    ctx.beginPath();
    ctx.arc(14, 0, 66, -0.95 + progress * 0.2, 0.95 + progress * 0.2);
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 14 * (1 - progress * 0.5);
    ctx.lineCap = 'round';
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(14, 0, 56, -0.85, 0.85);
    ctx.strokeStyle = '#22d3ee';
    ctx.lineWidth = 6;
    ctx.stroke();
    ctx.restore();
  }

  ctx.translate(0, -beatBob);
  ctx.scale(player.squashX * flip, player.squashY);

  const hurt = player.hurtFlashTimer > 0;
  const bodyColor = hurt ? '#ffffff' : '#22d3ee';
  const hoodieColor = hurt ? '#ffffff' : '#7e22ce';

  // Animated cartoon shoes/feet
  drawOutlinedRoundRect(ctx, -14 + stride * 7, 10, 12, 9, 4, '#ef4444', 3);
  drawOutlinedRoundRect(ctx, 2 - stride * 7, 10, 12, 9, 4, '#ef4444', 3);

  // Torso (cartoon FNF hoodie)
  drawOutlinedRoundRect(ctx, -15, -12, 30, 25, 10, hoodieColor, 4);
  // Yellow hoodie zipper & pocket stripe
  ctx.fillStyle = '#fde047';
  ctx.fillRect(-2, -10, 4, 18);

  // Animated back arm
  drawOutlinedCircle(ctx, -16 - stride * 4, 1, 6, bodyColor, 3);

  // Head
  drawOutlinedCircle(ctx, 0, -22, 16, hurt ? '#ffffff' : '#fde68a', 4);

  // Backwards FNF-style Cyan Cap
  ctx.beginPath();
  ctx.arc(0, -26, 16, Math.PI, 0);
  ctx.closePath();
  ctx.fillStyle = bodyColor;
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = INK;
  ctx.stroke();
  // Cap brim pointing backward
  drawOutlinedRoundRect(ctx, -23, -27, 14, 7, 3, '#fde047', 3);

  // Expressive Cartoon Eyes
  ctx.fillStyle = INK;
  ctx.beginPath();
  ctx.ellipse(4, -20, 3, 4.5, 0, 0, Math.PI * 2);
  ctx.ellipse(11, -20, 2.5, 4, 0, 0, Math.PI * 2);
  ctx.fill();
  // Eye shine
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(3, -22, 2, 2);
  ctx.fillRect(10, -22, 1.5, 2);
  // Determined brow
  ctx.beginPath();
  ctx.moveTo(1, -27);
  ctx.lineTo(13, -25);
  ctx.lineWidth = 3;
  ctx.strokeStyle = INK;
  ctx.stroke();

  // Weapon hand + Beat Blade / Mic-Sword
  ctx.save();
  ctx.translate(15, 0);
  const swingOffset = player.slashTimer > 0 ? 1.15 : stride * 0.25;
  ctx.rotate(swingOffset);
  drawOutlinedRoundRect(ctx, -2, -22, 8, 22, 4, '#fde047', 3);
  drawOutlinedCircle(ctx, 2, -24, 7, '#ec4899', 3);
  drawOutlinedCircle(ctx, 0, 2, 6, '#fde68a', 3);
  ctx.restore();

  ctx.restore();

  // Carried Knowledge Orb floating above head
  if (player.carryingOrb) {
    const orbY = player.y - 54 + Math.sin(beatPhase * Math.PI * 4) * 4;
    ctx.save();
    ctx.beginPath();
    ctx.arc(player.x, orbY, 17, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(250, 204, 21, 0.35)';
    ctx.fill();
    drawOutlinedCircle(ctx, player.x, orbY, 12, '#fde047', 3);
    ctx.restore();
  }

  // Subtle aim pointer reticle near player
  if (showAimReticle) {
    const aimAngle = Math.atan2(aimWorldY - player.y, aimWorldX - player.x);
    const ptrX = player.x + Math.cos(aimAngle) * 36;
    const ptrY = player.y + Math.sin(aimAngle) * 36;
    ctx.save();
    ctx.translate(ptrX, ptrY);
    ctx.rotate(aimAngle);
    ctx.beginPath();
    ctx.moveTo(8, 0);
    ctx.lineTo(-4, -5);
    ctx.lineTo(-4, 5);
    ctx.closePath();
    ctx.fillStyle = '#fde047';
    ctx.fill();
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = INK;
    ctx.stroke();
    ctx.restore();
  }
}

export function drawRoom1MonsterSprite(
  ctx: CanvasRenderingContext2D,
  monster: MonsterEntity,
  beatPhase: number,
  showHpBar = true
) {
  if (monster.defeated) return;

  // Telegraph visuals on floor BEFORE monster body
  if (monster.phase === 'telegraph_lunge') {
    ctx.save();
    ctx.translate(monster.x, monster.y);
    const angle = Math.atan2(monster.lungeDirY, monster.lungeDirX);
    ctx.rotate(angle);
    ctx.fillStyle = 'rgba(239, 68, 68, 0.32)';
    ctx.fillRect(0, -24, 260, 48);
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 3;
    ctx.setLineDash([10, 8]);
    ctx.strokeRect(0, -24, 260, 48);
    ctx.restore();
  } else if (monster.phase === 'telegraph_slam') {
    const maxR = monster.enraged ? 150 : 128;
    const progress = 1 - monster.phaseTimer / (monster.enraged ? 0.44 : 0.56);
    ctx.save();
    ctx.beginPath();
    ctx.arc(monster.x, monster.y, maxR, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(236, 72, 153, 0.22)';
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = '#fde047';
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(monster.x, monster.y, maxR * Math.max(0.1, progress), 0, Math.PI * 2);
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.restore();
  } else if (monster.phase === 'slam') {
    ctx.save();
    ctx.beginPath();
    ctx.arc(monster.x, monster.y, monster.slamRadius, 0, Math.PI * 2);
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 10;
    ctx.stroke();
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.restore();
  }

  ctx.save();
  ctx.translate(monster.x, monster.y);

  // KO spin & shrink
  if (monster.phase === 'ko') {
    const t = Math.max(0, monster.koTimer / 0.42);
    ctx.rotate((1 - t) * 8);
    ctx.scale(t, t);
  }

  // Shadow
  ctx.beginPath();
  ctx.ellipse(0, 24, 28, 11, 0, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(9, 5, 20, 0.6)';
  ctx.fill();

  const stride = Math.sin(monster.walkCycle);
  const beatBob = Math.abs(Math.sin(beatPhase * Math.PI * 2)) * 4;
  const isTelegraph =
    monster.phase === 'telegraph_lunge' || monster.phase === 'telegraph_slam';
  const shakeX = isTelegraph ? (Math.random() - 0.5) * 6 : 0;
  const scaleSquashX = isTelegraph ? 1.16 : monster.phase === 'lunge' ? 1.2 : 1.0;
  const scaleSquashY = isTelegraph ? 0.84 : monster.phase === 'lunge' ? 0.86 : 1.0;

  ctx.translate(shakeX, -beatBob);
  ctx.scale(monster.facingX * scaleSquashX, scaleSquashY);

  const hurt = monster.hurtFlashTimer > 0;
  const mainColor = hurt ? '#ffffff' : monster.enraged ? '#f43f5e' : '#ec4899';
  const darkColor = hurt ? '#ffffff' : '#9d174d';

  // Enraged flame aura
  if (monster.enraged && !hurt) {
    ctx.beginPath();
    ctx.arc(0, -6, 39 + Math.sin(beatPhase * Math.PI * 8) * 3, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(250, 204, 21, 0.25)';
    ctx.fill();
  }

  // Stomping legs
  drawOutlinedRoundRect(ctx, -20 + stride * 8, 12, 14, 13, 5, darkColor, 4);
  drawOutlinedRoundRect(ctx, 6 - stride * 8, 12, 14, 13, 5, darkColor, 4);

  // Bulky FNF Monster Body
  drawOutlinedRoundRect(ctx, -26, -24, 52, 42, 16, mainColor, 4);

  // Horns
  ctx.beginPath();
  ctx.moveTo(-18, -22);
  ctx.lineTo(-28, -42);
  ctx.lineTo(-8, -24);
  ctx.closePath();
  ctx.fillStyle = '#fde047';
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = INK;
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(18, -22);
  ctx.lineTo(28, -42);
  ctx.lineTo(8, -24);
  ctx.closePath();
  ctx.fillStyle = '#fde047';
  ctx.fill();
  ctx.stroke();

  // Glowing Yellow Eyes
  drawOutlinedCircle(ctx, -9, -10, 6.5, '#fde047', 3);
  drawOutlinedCircle(ctx, 11, -10, 6.5, '#fde047', 3);
  ctx.fillStyle = INK;
  ctx.beginPath();
  ctx.arc(-8, -10, 2.5, 0, Math.PI * 2);
  ctx.arc(12, -10, 2.5, 0, Math.PI * 2);
  ctx.fill();

  // Jagged grin
  ctx.beginPath();
  ctx.moveTo(-14, 5);
  ctx.lineTo(-7, 10);
  ctx.lineTo(0, 4);
  ctx.lineTo(7, 10);
  ctx.lineTo(15, 5);
  ctx.strokeStyle = '#fde047';
  ctx.lineWidth = 4;
  ctx.lineJoin = 'round';
  ctx.stroke();

  // Clawed arms
  drawOutlinedCircle(ctx, -28, -2 + stride * 4, 8, darkColor, 3);
  drawOutlinedCircle(ctx, 28, -2 - stride * 4, 8, darkColor, 3);

  ctx.restore();

  // Overhead Monster HP Bar + Warning Icon
  if (showHpBar && monster.phase !== 'ko') {
    const barW = 78;
    const barH = 12;
    const bx = monster.x - barW / 2;
    const by = monster.y - 62;
    drawOutlinedRoundRect(ctx, bx, by, barW, barH, 5, '#1e0836', 3);
    const ratio = Math.max(0, monster.hp / monster.maxHp);
    if (ratio > 0) {
      ctx.fillStyle = monster.enraged ? '#fde047' : '#ef4444';
      ctx.beginPath();
      ctx.roundRect(bx + 2, by + 2, (barW - 4) * ratio, barH - 4, 3);
      ctx.fill();
    }

    if (isTelegraph) {
      ctx.font = '900 18px Fredoka, sans-serif';
      ctx.textAlign = 'center';
      ctx.lineWidth = 5;
      ctx.strokeStyle = INK;
      ctx.strokeText('! DODGE !', monster.x, by - 8);
      ctx.fillStyle = '#fde047';
      ctx.fillText('! DODGE !', monster.x, by - 8);
    } else if (monster.enraged) {
      ctx.font = '900 12px Fredoka, sans-serif';
      ctx.textAlign = 'center';
      ctx.lineWidth = 4;
      ctx.strokeStyle = INK;
      ctx.strokeText('ENRAGED', monster.x, by - 7);
      ctx.fillStyle = '#fde047';
      ctx.fillText('ENRAGED', monster.x, by - 7);
    }
  }
}

export function drawKnowledgeOrb(
  ctx: CanvasRenderingContext2D,
  orb: OrbEntity,
  beatPhase: number
) {
  if (!orb.active) return;
  const bob = Math.sin(beatPhase * Math.PI * 4) * 5;
  ctx.save();
  ctx.translate(orb.x, orb.y + bob);

  // Outer glow
  ctx.beginPath();
  ctx.arc(0, 0, 26, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(250, 204, 21, 0.35)';
  ctx.fill();

  drawOutlinedCircle(ctx, 0, 0, 15, '#fde047', 4);
  drawOutlinedCircle(ctx, -4, -4, 4, '#ffffff', 0);

  ctx.font = '900 13px Fredoka, sans-serif';
  ctx.textAlign = 'center';
  ctx.lineWidth = 4;
  ctx.strokeStyle = INK;
  ctx.strokeText('KNOWLEDGE ORB', 0, -24);
  ctx.fillStyle = '#fde047';
  ctx.fillText('KNOWLEDGE ORB', 0, -24);
  ctx.restore();
}

export function drawAnswerHoles(
  ctx: CanvasRenderingContext2D,
  holes: HoleEntity[],
  carryingOrb: boolean
) {
  for (const hole of holes) {
    ctx.save();
    ctx.translate(hole.x, hole.y);

    const fill = hole.solved
      ? '#4ade80'
      : hole.flashTimer > 0
      ? '#ef4444'
      : carryingOrb
      ? '#7e22ce'
      : '#2e1065';

    drawOutlinedCircle(ctx, 0, 0, hole.radius + 8, '#a855f7', 4);
    drawOutlinedCircle(ctx, 0, 0, hole.radius - 2, fill, 4);

    ctx.font = '900 15px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText(hole.label, 0, hole.radius + 26);
    ctx.fillStyle = hole.solved ? '#4ade80' : '#fde047';
    ctx.fillText(hole.label, 0, hole.radius + 26);
    ctx.restore();
  }
}

export function drawTreasureChests(
  ctx: CanvasRenderingContext2D,
  chests: ChestEntity[],
  beatPhase: number
) {
  for (const chest of chests) {
    ctx.save();
    const bounce = chest.opened ? 0 : Math.abs(Math.sin(beatPhase * Math.PI * 2 + chest.id)) * 3;
    ctx.translate(chest.x, chest.y - bounce);

    // Shadow
    ctx.beginPath();
    ctx.ellipse(0, 22, 34, 10, 0, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(9, 5, 20, 0.5)';
    ctx.fill();

    const baseColor = chest.trapped
      ? '#ef4444'
      : chest.opened
      ? '#4ade80'
      : '#b45309';

    // Chest box
    drawOutlinedRoundRect(ctx, -30, -14, 60, 34, 8, baseColor, 4);
    // Gold lid
    const lidOffset = chest.opened ? -14 : 0;
    drawOutlinedRoundRect(ctx, -32, -26 + lidOffset, 64, 16, 7, '#fde047', 4);
    // Lock clasp
    drawOutlinedRoundRect(ctx, -6, -16, 12, 12, 3, '#22d3ee', 3);

    // Choice text
    ctx.font = '900 14px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText(chest.label, 0, 40);
    ctx.fillStyle = chest.trapped ? '#fca5a5' : '#fde047';
    ctx.fillText(chest.label, 0, 40);

    ctx.restore();
  }
}

export function drawAncientPlates(
  ctx: CanvasRenderingContext2D,
  plates: PlateEntity[],
  beatPhase: number
) {
  for (const plate of plates) {
    ctx.save();
    ctx.translate(plate.x, plate.y);
    const half = plate.size / 2;

    const fill =
      plate.errorFlash > 0
        ? '#ef4444'
        : plate.activated
        ? '#4ade80'
        : '#6b21a8';

    drawOutlinedRoundRect(ctx, -half, -half, plate.size, plate.size, 14, fill, 4);

    // Inner rune ring
    const pulse = plate.activated ? 1 + Math.sin(beatPhase * Math.PI * 4) * 0.06 : 1;
    ctx.beginPath();
    ctx.arc(0, 0, half * 0.58 * pulse, 0, Math.PI * 2);
    ctx.strokeStyle = plate.activated ? '#090514' : '#fde047';
    ctx.lineWidth = 3;
    ctx.stroke();

    ctx.font = '900 14px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText(plate.label, 0, half + 22);
    ctx.fillStyle = plate.activated ? '#4ade80' : '#fde047';
    ctx.fillText(plate.label, 0, half + 22);

    ctx.restore();
  }
}

export function drawArcheryTargetsAndArrows(
  ctx: CanvasRenderingContext2D,
  targets: TargetEntity[],
  arrows: ArrowEntity[]
) {
  for (const t of targets) {
    ctx.save();
    ctx.translate(t.x, t.y);

    const outerColor =
      t.hitState === 'hit_ok'
        ? '#4ade80'
        : t.hitState === 'hit_bad'
        ? '#ef4444'
        : '#ffffff';

    drawOutlinedCircle(ctx, 0, 0, t.radius, outerColor, 4);
    drawOutlinedCircle(ctx, 0, 0, t.radius * 0.65, '#ec4899', 3);
    drawOutlinedCircle(ctx, 0, 0, t.radius * 0.3, '#fde047', 3);

    ctx.font = '900 14px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText(t.label, 0, t.radius + 22);
    ctx.fillStyle = t.hitState === 'hit_ok' ? '#4ade80' : '#fde047';
    ctx.fillText(t.label, 0, t.radius + 22);
    ctx.restore();
  }

  for (const arrow of arrows) {
    if (!arrow.active) continue;
    ctx.save();
    ctx.translate(arrow.x, arrow.y);
    ctx.rotate(arrow.angle);
    drawOutlinedRoundRect(ctx, -16, -4, 30, 8, 3, '#22d3ee', 3);
    ctx.beginPath();
    ctx.moveTo(20, 0);
    ctx.lineTo(8, -7);
    ctx.lineTo(8, 7);
    ctx.closePath();
    ctx.fillStyle = '#fde047';
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = INK;
    ctx.stroke();
    ctx.restore();
  }
}

export function drawBossChamberEntities(
  ctx: CanvasRenderingContext2D,
  boss: BossState,
  beatPhase: number
) {
  // Exit Portal
  if (boss.portalActive) {
    ctx.save();
    ctx.translate(boss.portalX, boss.portalY);
    const spin = beatPhase * Math.PI * 2;
    drawOutlinedCircle(ctx, 0, 0, 44, '#4ade80', 5);
    ctx.rotate(spin);
    drawOutlinedRoundRect(ctx, -26, -26, 52, 52, 12, '#22d3ee', 4);
    ctx.rotate(-spin);
    ctx.font = '900 15px Fredoka, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText('EXIT PORTAL', 0, -54);
    ctx.fillStyle = '#fde047';
    ctx.fillText('EXIT PORTAL', 0, -54);
    ctx.restore();
  }

  if (boss.defeated) return;

  const bob = Math.sin(beatPhase * Math.PI * 2) * 8;
  ctx.save();
  ctx.translate(boss.x, boss.y + bob);

  // Shadow
  ctx.beginPath();
  ctx.ellipse(0, 56 - bob, 50, 14, 0, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(9, 5, 20, 0.55)';
  ctx.fill();

  const hurt = boss.hurtFlashTimer > 0;
  const bodyFill = hurt ? '#ffffff' : '#9333ea';

  // Floating Boss Hands
  const handOffset = Math.cos(beatPhase * Math.PI * 2) * 7;
  drawOutlinedCircle(ctx, -64, 8 + handOffset, 15, '#ec4899', 4);
  drawOutlinedCircle(ctx, 64, 8 - handOffset, 15, '#ec4899', 4);

  // Cape/Body
  drawOutlinedRoundRect(ctx, -40, -24, 80, 72, 24, bodyFill, 5);
  // Crown
  ctx.beginPath();
  ctx.moveTo(-26, -24);
  ctx.lineTo(-32, -52);
  ctx.lineTo(-10, -34);
  ctx.lineTo(0, -58);
  ctx.lineTo(10, -34);
  ctx.lineTo(32, -52);
  ctx.lineTo(26, -24);
  ctx.closePath();
  ctx.fillStyle = '#fde047';
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = INK;
  ctx.stroke();

  // Boss Eyes
  drawOutlinedCircle(ctx, -15, -4, 9, '#fde047', 3);
  drawOutlinedCircle(ctx, 15, -4, 9, '#fde047', 3);
  ctx.fillStyle = INK;
  ctx.beginPath();
  ctx.arc(-15, -4, 3.5, 0, Math.PI * 2);
  ctx.arc(15, -4, 3.5, 0, Math.PI * 2);
  ctx.fill();

  // Boss Label
  ctx.font = '900 16px Fredoka, sans-serif';
  ctx.textAlign = 'center';
  ctx.lineWidth = 5;
  ctx.strokeStyle = INK;
  ctx.strokeText(`RHYTHM WARDEN · HP ${boss.hp}/${boss.maxHp}`, 0, -68);
  ctx.fillStyle = '#fde047';
  ctx.fillText(`RHYTHM WARDEN · HP ${boss.hp}/${boss.maxHp}`, 0, -68);
  ctx.restore();
}

export function drawParticlesAndPopups(
  ctx: CanvasRenderingContext2D,
  particles: Particle[],
  popups: FloatingText[]
) {
  for (const p of particles) {
    if (!p.active) continue;
    const alpha = Math.max(0, p.life / p.maxLife);
    ctx.save();
    ctx.globalAlpha = alpha;
    drawOutlinedCircle(ctx, p.x, p.y, p.size * (0.5 + alpha * 0.5), p.color, 2.5);
    ctx.restore();
  }

  for (const f of popups) {
    if (!f.active) continue;
    const alpha = Math.max(0, f.life / f.maxLife);
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = `900 ${Math.round(18 * f.scale)}px Fredoka, sans-serif`;
    ctx.textAlign = 'center';
    ctx.lineWidth = 5;
    ctx.strokeStyle = INK;
    ctx.strokeText(f.text, f.x, f.y);
    ctx.fillStyle = f.color;
    ctx.fillText(f.text, f.x, f.y);
    ctx.restore();
  }
}
