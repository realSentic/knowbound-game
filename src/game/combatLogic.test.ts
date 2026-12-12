import { getAnswerOptions } from './answerOptions';
import test from 'node:test';
import assert from 'node:assert/strict';
import { deflateSync } from 'node:zlib';
import {
  applyMonsterHit,
  ARCHERS_BARRIER_Y,
  findNearbyChest,
  layoutRunePlates,
  WALL_PAD,
  ARENA_H,
  ARENA_W,
  createInitialPlayer,
  createRoom1Monster,
  enforceRoomBarriers,
  evaluatePlayerSlash,
  stepRoom1Monster,
  isPlayerAtNorthDoor,
  DOOR_X,
  DOOR_Y,
} from './combatLogic';
import { ARCANE_BLAST_DAMAGE, HEROES } from './heroes';
import { buildGeminiDungeon, readStudyDeck } from './geminiDungeon';
import { DEFAULT_DATASET } from './defaultQuestions';
import {
  extractTextFromPdfBuffer,
  generateDungeonDatasetFromText,
  randomizeDatasetRooms,
  validatePdfFileSelection,
} from './pdfQuestionEngine';
import { OrbEntity } from './types';
import {
  ROOM_PALETTES_3D,
  simToWorldX,
  simToWorldZ,
  worldToSimX,
  worldToSimY,
} from './world3dMath';

function makeOrb(): OrbEntity {
  return { active: false, x: 0, y: 0, radius: 18, bobPhase: 0 };
}

test('Room 1 monster actively follows the player across frames', () => {
  const player = createInitialPlayer();
  const monster = createRoom1Monster();
  const orb = makeOrb();

  const initialDist = Math.hypot(player.x - monster.x, player.y - monster.y);
  for (let i = 0; i < 20; i++) {
    stepRoom1Monster(monster, player, orb, 0.05);
  }
  const afterDist = Math.hypot(player.x - monster.x, player.y - monster.y);
  assert.ok(afterDist < initialDist, `expected monster to close distance (${afterDist} < ${initialDist})`);
});

test('Room 1 monster telegraphs lunge and deals damage on un-dodged hit', () => {
  const player = createInitialPlayer();
  const monster = createRoom1Monster();
  const orb = makeOrb();

  // Place player in mid-range and let cooldown expire
  player.x = monster.x;
  player.y = monster.y + 160;
  monster.attackCooldown = 0.01;

  const res = stepRoom1Monster(monster, player, orb, 0.05);
  assert.equal(res.telegraphStarted, 'lunge');
  assert.equal(monster.phase, 'telegraph_lunge');

  // Step through telegraph into active lunge
  let hitDamage = 0;
  for (let i = 0; i < 30; i++) {
    const step = stepRoom1Monster(monster, player, orb, 0.04);
    hitDamage += step.playerDamaged;
  }
  assert.ok(hitDamage > 0, 'lunge should damage stationary player');
});

test('Left-click slash damages monster, triggers rage below 50% HP, and drops Knowledge Orb on KO', () => {
  const player = createInitialPlayer();
  const monster = createRoom1Monster();
  const orb = makeOrb();

  player.x = monster.x;
  player.y = monster.y + 70;
  const aimUp = -Math.PI / 2;

  const hit1 = evaluatePlayerSlash(player, monster, aimUp, 0);
  assert.equal(hit1.hit, true);
  assert.equal(monster.hp, 100);
  assert.equal(monster.enraged, false);

  // Deal enough slashes to drop below 50% and then KO
  evaluatePlayerSlash(player, monster, aimUp, 1);
  evaluatePlayerSlash(player, monster, aimUp, 2);
  assert.equal(monster.enraged, true);

  let defeated = false;
  for (let i = 0; i < 6; i++) {
    player.y = monster.y + 70;
    const res = evaluatePlayerSlash(player, monster, aimUp, 3);
    if (res.defeatedNow) defeated = true;
  }
  assert.equal(defeated, true);
  assert.equal(monster.phase, 'ko');

  // Advance KO timer to drop the orb
  for (let i = 0; i < 12; i++) {
    stepRoom1Monster(monster, player, orb, 0.05);
  }
  assert.equal(monster.defeated, true);
  assert.equal(orb.active, true);
});

test('North door transition requires roomCleared', () => {
  const player = createInitialPlayer();
  player.x = DOOR_X;
  player.y = DOOR_Y + 10;
  assert.equal(isPlayerAtNorthDoor(player, false), false);
  assert.equal(isPlayerAtNorthDoor(player, true), true);
});

test('PDF text question generator produces randomized trial rooms ending with boss_chamber', () => {
  const sampleText = `
    Chapter 1: Distributed Systems
    A Consensus Protocol is a fault-tolerant mechanism for agreeing on shared state across nodes.
    Replication is the process of maintaining redundant copies of data across multiple servers.
    Partition Tolerance ensures the system continues operating despite dropped network messages.
    Primary stages include leader election, log replication, and state commitment.
  `;
  const dataset = generateDungeonDatasetFromText(sampleText, 'distributed.pdf', 77);
  assert.equal(dataset.questions.length, 5);
  const validTrials = new Set([
    'monster_arena',
    'treasure_chamber',
    'ancient_trial',
    'archers_trial',
  ]);
  for (let i = 0; i < 4; i++) {
    assert.ok(validTrials.has(dataset.questions[i].room_type));
  }
  assert.equal(dataset.questions[4].room_type, 'boss_chamber');
  assert.equal(dataset.questions[4].boss_rounds?.length, 3);
});

test('3D world coordinate conversion round-trips cleanly and defines all 5 room palettes', () => {
  const wx = simToWorldX(ARENA_W * 0.5);
  const wz = simToWorldZ(ARENA_H * 0.5);
  assert.equal(wx, 0);
  assert.equal(wz, 0);

  const sampleX = 312;
  const sampleY = 448;
  assert.ok(Math.abs(worldToSimX(simToWorldX(sampleX)) - sampleX) < 1e-6);
  assert.ok(Math.abs(worldToSimY(simToWorldZ(sampleY)) - sampleY) < 1e-6);
  assert.equal(Object.keys(ROOM_PALETTES_3D).length, 5);
});

test('validatePdfFileSelection rejects non-PDF files and accepts valid PDFs', () => {
  assert.match(
    validatePdfFileSelection({ name: 'notes.txt', type: 'text/plain', size: 240 }) ?? '',
    /please upload a \.pdf file/i
  );
  assert.match(
    validatePdfFileSelection({ name: 'diagram.png', type: 'image/png', size: 1200 }) ?? '',
    /please upload a \.pdf file/i
  );
  assert.match(
    validatePdfFileSelection({ name: 'empty.pdf', type: 'application/pdf', size: 0 }) ?? '',
    /empty/i
  );
  assert.equal(
    validatePdfFileSelection({ name: 'biology_notes.PDF', type: 'application/pdf', size: 1024 }),
    null
  );
});

test('extractTextFromPdfBuffer decodes compressed FlateDecode PDFs and rejects disguised non-PDFs', async () => {
  // Disguised non-PDF file
  const fakeBytes = new TextEncoder().encode('This is just plain text renamed to .pdf');
  await assert.rejects(
    () => extractTextFromPdfBuffer(fakeBytes.buffer),
    /not a valid PDF document/i
  );

  // Real FlateDecode compressed PDF with nested dictionary
  const contentStream = Buffer.from(
    'BT /F1 14 Tf 72 720 Td (Mitochondria is the powerhouse organelle generating ATP energy.) Tj 0 -24 Td (Photosynthesis converts sunlight into chemical glucose inside chloroplasts.) Tj ET',
    'latin1'
  );
  const compressed = deflateSync(contentStream);
  const pre = Buffer.from(
    `%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n4 0 obj << /Filter /FlateDecode /DecodeParms << /Predictor 1 >> /Length ${compressed.length} >> stream\n`,
    'latin1'
  );
  const post = Buffer.from(
    `\nendstream endobj\n5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF`,
    'latin1'
  );
  const pdfBuf = Buffer.concat([pre, compressed, post]);
  const extracted = await extractTextFromPdfBuffer(
    pdfBuf.buffer.slice(pdfBuf.byteOffset, pdfBuf.byteOffset + pdfBuf.byteLength)
  );
  assert.match(extracted, /Mitochondria/);
  assert.match(extracted, /Photosynthesis/);
});

test("Archer's Trial barrier blocks player before clearing and unlocks North Door after correct target hit", () => {
  const player = createInitialPlayer();
  player.x = DOOR_X;
  player.y = DOOR_Y + 10;

  // Before hitting the correct target, player is held behind the barrier
  enforceRoomBarriers(player, 'archers_trial', false);
  assert.equal(player.y, ARCHERS_BARRIER_Y);
  assert.equal(isPlayerAtNorthDoor(player, false), false);

  // Once the correct target is hit, player can walk all the way to the North Door
  player.y = DOOR_Y + 10;
  enforceRoomBarriers(player, 'archers_trial', true);
  assert.equal(player.y, DOOR_Y + 10);
  assert.equal(isPlayerAtNorthDoor(player, true), true);
});

test('PDF generator and default deck scale dynamically beyond 5 questions when more material exists', () => {
  assert.ok(
    DEFAULT_DATASET.questions.length > 5,
    `expected default dataset to exceed 5 rooms, got ${DEFAULT_DATASET.questions.length}`
  );

  const richStudyText = `
    Mitosis is the cellular division process producing two genetically identical daughter nuclei.
    Meiosis is the specialized reduction division that creates haploid gametes for sexual reproduction.
    Osmosis refers to the passive movement of water molecules across a selectively permeable membrane.
    Diffusion represents the net movement of solute particles down a concentration gradient.
    Ribosomes synthesize polypeptide chains by translating messenger RNA codons in the cytoplasm.
    Chloroplasts capture solar photons inside thylakoid membranes to drive carbohydrate synthesis.
    Glycolysis breaks down six-carbon glucose molecules into pyruvate while yielding net ATP energy.
    Enzymes lower the activation energy barrier required for biochemical reactions inside cells.
    Homeostasis maintains stable internal temperature and chemical balance despite external shifts.
    Transcription copies genetic instructions from DNA templates into complementary RNA strands.
  `;
  const dataset = generateDungeonDatasetFromText(richStudyText, 'cell_biology.pdf', 101);
  assert.equal(dataset.questions.length, 10);
  assert.equal(dataset.questions[dataset.questions.length - 1].room_type, 'boss_chamber');
  assert.equal(dataset.questions[dataset.questions.length - 1].boss_rounds?.length, 5);
  const uniquePrompts = new Set(dataset.questions.map((q) => q.prompt));
  assert.ok(uniquePrompts.size >= 9, `expected distinct room prompts, got ${uniquePrompts.size}`);
});

test('randomizeDatasetRooms truly varies intermediate room order and types while always keeping boss_chamber last', () => {
  let s1 = 11;
  const rng1 = () => {
    s1 = (s1 * 16807) % 2147483647;
    return (s1 - 1) / 2147483646;
  };
  let s2 = 9991;
  const rng2 = () => {
    s2 = (s2 * 16807) % 2147483647;
    return (s2 - 1) / 2147483646;
  };

  const runA = randomizeDatasetRooms(DEFAULT_DATASET, rng1);
  const runB = randomizeDatasetRooms(DEFAULT_DATASET, rng2);

  assert.equal(runA.questions.length, DEFAULT_DATASET.questions.length);
  assert.equal(runB.questions.length, DEFAULT_DATASET.questions.length);
  assert.equal(runA.questions[runA.questions.length - 1].room_type, 'boss_chamber');
  assert.equal(runB.questions[runB.questions.length - 1].room_type, 'boss_chamber');

  const sigA = runA.questions.map((q) => `${q.id}:${q.room_type}`).join('|');
  const sigB = runB.questions.map((q) => `${q.id}:${q.room_type}`).join('|');
  assert.notEqual(sigA, sigB, 'expected different random seeds to yield distinct room sequences');
});

test('hero vitality applies the Vanguard health bonus', () => {
  const vanguard = HEROES[1];
  const player = createInitialPlayer(vanguard.health);
  assert.equal(player.hp, 145);
  assert.equal(player.maxHp, 145);
});

test('Heavy Strike hits behind the Vanguard at double base damage', () => {
  const vanguard = HEROES[1];
  const player = createInitialPlayer(vanguard.health);
  const monster = createRoom1Monster();
  monster.x = player.x;
  monster.y = player.y - 150;
  const facingAway = Math.PI / 2;

  assert.equal(evaluatePlayerSlash(player, monster, facingAway, 0, vanguard.damage).hit, false);
  const strike = evaluatePlayerSlash(player, monster, facingAway, 2, vanguard.damage * 2, true);
  assert.equal(strike.damage, 48);
  assert.equal(monster.hp, monster.maxHp - 48);
});

test('Arcane Blast damage uses the shared monster knockout path from range', () => {
  const monster = createRoom1Monster();
  const player = createInitialPlayer(HEROES[2].health);
  monster.hp = 42;
  const hit = applyMonsterHit(monster, player.x, player.y, ARCANE_BLAST_DAMAGE);
  assert.equal(hit.damage, 42);
  assert.equal(hit.defeatedNow, true);
  assert.equal(monster.phase, 'ko');
  assert.equal(applyMonsterHit(monster, player.x, player.y, ARCANE_BLAST_DAMAGE).hit, false);
});

test('answer layouts retain all four choices when the shuffled correct answer is last', () => {
  const choices = ['Compiler', 'Browser', 'Linker', 'Kernel'];
  const options = getAnswerOptions(choices, 'Kernel');

  assert.deepEqual(options.map(({ label }) => label), choices);
  assert.deepEqual(options.filter(({ correct }) => correct), [{ label: 'Kernel', correct: true }]);
});

test('answer layouts retain exactly one correct choice in legacy decks', () => {
  const choices = ['Compiler', 'Browser', 'LINKER', 'Loader', ' Kernel ', 'kernel'];
  const options = getAnswerOptions(choices, 'Kernel');

  assert.equal(options.length, 4);
  assert.deepEqual(options.filter(({ correct }) => correct), [{ label: 'Kernel', correct: true }]);
  assert.deepEqual(getAnswerOptions(['Compiler', 'compiler', 'Browser'], 'Kernel'), [
    { label: 'Compiler', correct: false },
    { label: 'Browser', correct: false },
    { label: 'Kernel', correct: true },
  ]);
});

function makeGeminiDeck(processes: string[][]) {
  return {
    questions: Array.from({ length: 7 }, (_, index) => ({
      topic: 'Study guide',
      prompt: `Multiple-choice question ${index + 1}`,
      choices: ['First choice', 'Second choice', 'Third choice', 'Fourth choice'],
      answer: 'First choice',
      explanation: 'The source supports the first choice.',
      source_excerpt: 'Supporting text.',
    })),
    sequence_questions: processes.map((steps, index) => ({
      topic: 'Procedure',
      prompt: `What is the correct order for procedure ${index + 1}?`,
      steps,
      explanation: 'The procedure follows this order.',
      source_excerpt: steps.join('. '),
    })),
  };
}

test('Gemini process questions survive API validation and become separate rune rooms', () => {
  const processes = [['Plan', 'Build', 'Review'], ['Collect', 'Sort', 'Analyze', 'Verify', 'Report']];
  const reviewed = readStudyDeck(makeGeminiDeck(processes));
  const dataset = buildGeminiDungeon(reviewed, 'procedures.pdf', 42);
  for (const deck of [dataset, randomizeDatasetRooms(dataset, () => 0.4)]) {
    const rooms = deck.questions.filter((q) => q.room_type === 'ancient_trial');
    assert.equal(rooms.length, 2);
    for (const steps of processes) {
      const room = rooms.find((q) => q.sequence_steps?.length === steps.length)!;
      assert.deepEqual(room.answer, steps);
      const plates = layoutRunePlates(room.sequence_steps!, room.choices);
      assert.equal(plates.length, steps.length);
      assert.deepEqual(new Set(plates.map((plate) => plate.label)), new Set(steps));
      assert.notDeepEqual(plates.map((plate) => plate.label), steps);
    }
    assert.equal(deck.questions.at(-1)?.room_type, 'boss_chamber');
    assert.equal(deck.questions.at(-1)?.boss_rounds?.length, 3);
  }
});

test('Gemini omits rune rooms for a deck without a process and rejects repeated steps', () => {
  const { questions } = makeGeminiDeck([]);
  const dataset = buildGeminiDungeon({ questions }, 'facts.pdf', 42);
  assert.equal(dataset.questions.some((q) => q.room_type === 'ancient_trial'), false);
  assert.throws(() => readStudyDeck(makeGeminiDeck([['Prepare', 'Prepare']])), /distinct steps/);
});

test('longer rune layouts keep all plates in bounds and discard stray distractors', () => {
  const steps = Array.from({ length: 16 }, (_, index) => `Step ${index + 1}`);
  const plates = layoutRunePlates(steps, ['Decoy', ...steps, steps[0]]);
  assert.equal(plates.length, 16);
  assert.ok(plates.every(({ x, y, size }) =>
    x - size / 2 > WALL_PAD && x + size / 2 < ARENA_W - WALL_PAD &&
    y - size / 2 > WALL_PAD && y + size / 2 < ARENA_H - WALL_PAD
  ));
  assert.ok(new Set(plates.map(({ y }) => y)).size > 1);
});

test('a short process PDF can produce a rune room and a one-question boss', () => {
  const deck = makeGeminiDeck([['Check', 'Prepare', 'Confirm']]);
  deck.questions.length = 1;
  const { questions } = buildGeminiDungeon(deck, 'short-procedure.pdf', 42);
  assert.deepEqual(questions.map((q) => q.room_type), ['ancient_trial', 'boss_chamber']);
  assert.equal(questions[1].boss_rounds?.length, 1);
});

test('chest previews and interaction pick the nearest unopened chest and keep its full answer', () => {
  const chest = {
    id: 0, x: 0, y: 0, width: 64, height: 48,
    label: 'The operating system schedules processes and manages memory.',
    isCorrect: true, opened: false, trapped: false, openAnim: 0,
  };
  const opened = { ...chest, id: 1, x: 20, opened: true };
  const farther = { ...chest, id: 2, x: 90 };
  assert.equal(findNearbyChest({ x: 22, y: 0 }, [opened, farther, chest])?.label, chest.label);
  assert.equal(findNearbyChest({ x: 300, y: 0 }, [opened, farther, chest]), null);
});
