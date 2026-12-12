import * as pdfjsLib from 'pdfjs-dist/legacy/build/pdf.mjs';
import 'pdfjs-dist/legacy/build/pdf.worker.mjs';
import { BossRound, DungeonDataset, QuestionItem, RoomType } from './types';

const STOPWORDS = new Set([
  'the', 'and', 'that', 'this', 'with', 'from', 'into', 'their', 'there',
  'which', 'these', 'those', 'have', 'has', 'had', 'were', 'was', 'are',
  'for', 'not', 'but', 'about', 'such', 'also', 'when', 'where', 'they',
  'them', 'been', 'being', 'more', 'most', 'some', 'each', 'many', 'only',
  'than', 'then', 'over', 'under', 'between', 'through', 'during', 'while',
  'used', 'using', 'called', 'known', 'refers', 'system', 'process',
]);

export function validatePdfFileSelection(file: Pick<File, 'name' | 'type' | 'size'>): string | null {
  const lowerName = file.name.trim().toLowerCase();
  const hasPdfExt = lowerName.endsWith('.pdf');
  const mime = (file.type || '').trim().toLowerCase();
  const hasBadMime = mime !== '' && mime !== 'application/pdf' && mime !== 'application/x-pdf';

  if (!hasPdfExt || hasBadMime) {
    return `Invalid file "${file.name}": please upload a .pdf file.`;
  }
  if (file.size === 0) {
    return `The uploaded PDF file "${file.name}" is empty.`;
  }
  return null;
}

function seededRandom(seed: number): () => number {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function shuffleWithRng<T>(arr: T[], rng: () => number): T[] {
  const copy = [...arr];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export async function extractTextFromPdfBuffer(buffer: ArrayBuffer): Promise<string> {
  const rawBytes = new Uint8Array(buffer);
  if (rawBytes.length === 0) {
    throw new Error('The uploaded PDF file is empty.');
  }

  const headerProbe = new TextDecoder('latin1').decode(rawBytes.subarray(0, 1024));
  if (!headerProbe.includes('%PDF-')) {
    throw new Error('This file is not a valid PDF document (missing %PDF- header).');
  }

  const loadingTask = pdfjsLib.getDocument({
    data: rawBytes.slice(),
    verbosity: 0,
    useWorkerFetch: false,
  });

  try {
    const doc = await loadingTask.promise;
    const maxPages = Math.min(doc.numPages, 60);
    const pageTexts: string[] = [];

    for (let pageNum = 1; pageNum <= maxPages; pageNum++) {
      const page = await doc.getPage(pageNum);
      const content = await page.getTextContent();
      const pieces: string[] = [];
      for (const item of content.items) {
        if ('str' in item && typeof item.str === 'string') {
          if (item.str) pieces.push(item.str);
          pieces.push(item.hasEOL ? '\n' : ' ');
        }
      }
      const joined = pieces.join('').trim();
      if (joined) pageTexts.push(joined);
    }

    const normalized = pageTexts
      .join('\n\n')
      .replace(/-\s*\n\s*/g, '')
      .replace(/[ \t]+/g, ' ')
      .replace(/\n{3,}/g, '\n\n')
      .trim();

    const alnum = normalized.match(/[A-Za-z0-9]/g)?.length ?? 0;
    if (alnum < 20) {
      throw new Error(
        'No readable text layer found in this PDF (it may be scanned or image-only).'
      );
    }
    return normalized;
  } catch (err) {
    if (err instanceof Error) {
      if (err.name === 'PasswordException') {
        throw new Error(
          'This PDF is password-protected or encrypted. Please upload an unlocked PDF.'
        );
      }
      if (err.name === 'InvalidPDFException' || err.name === 'MissingPDFException') {
        throw new Error('This file is corrupted or not a valid PDF document.');
      }
      throw err;
    }
    throw new Error('Unable to parse this PDF file.');
  } finally {
    await loadingTask.destroy().catch(() => {
      // Ignore cleanup errors
    });
  }
}

type StudyFact =
  | { kind: 'def'; term: string; desc: string; excerpt: string }
  | { kind: 'sent'; excerpt: string };

export function generateDungeonDatasetFromText(
  text: string,
  filename: string,
  seed = 42
): DungeonDataset {
  const rng = seededRandom(seed);
  const rawSentences = text
    .split(/(?<=[.!?])\s+|\n+/)
    .map((s) => s.trim())
    .filter((s) => s.length >= 16);

  const richSentences = rawSentences.filter(
    (s) => s.split(/\s+/).length >= 5 && !/^(?:chapter|section|unit|page)\s+\d+/i.test(s)
  );
  const safeSentences =
    richSentences.length >= 5
      ? richSentences
      : rawSentences.length > 0
      ? rawSentences
      : [text.trim()];

  const definitions: Array<{ term: string; desc: string; excerpt: string }> = [];
  const defExcerptSet = new Set<string>();
  for (const s of safeSentences) {
    const m = s.match(
      /^([A-Z][A-Za-z0-9\s-]{2,38}?)\s+(?:is|are|refers to|means|represents)\s+(.+)$/
    );
    if (m) {
      const term = m[1].replace(/^(?:The|An|A)\s+/i, '').trim();
      const desc = m[2].trim().replace(/\.$/, '');
      if (term.length >= 3 && desc.length >= 10) {
        definitions.push({ term, desc, excerpt: s });
        defExcerptSet.add(s);
      }
    }
  }

  const factItems: StudyFact[] = [
    ...definitions.map((d) => ({ kind: 'def' as const, ...d })),
    ...safeSentences
      .filter((s) => !defExcerptSet.has(s))
      .map((s) => ({ kind: 'sent' as const, excerpt: s })),
  ];

  const words = text.match(/\b[A-Za-z][A-Za-z0-9-]{3,}\b/g) ?? [];
  const freq = new Map<string, { label: string; count: number }>();
  for (const w of words) {
    const low = w.toLowerCase();
    if (STOPWORDS.has(low)) continue;
    const prev = freq.get(low);
    if (!prev) {
      freq.set(low, { label: w, count: 1 });
    } else {
      prev.count += 1;
      if (/^[A-Z]/.test(w)) prev.label = w;
    }
  }

  const rankedTerms = Array.from(freq.values())
    .sort((a, b) => b.count - a.count)
    .map((entry) => entry.label);

  const poolTerms = Array.from(
    new Set([
      ...definitions.map((d) => d.term),
      ...rankedTerms.filter((t) => /^[A-Z]/.test(t)),
      ...rankedTerms,
      'Kernel',
      'Pipeline',
      'Scheduler',
      'Algorithm',
      'Protocol',
      'Validation',
      'Throughput',
      'Abstraction',
    ])
  );

  const buildChoiceSet = (idx: number, count: number) => {
    const fact = factItems[idx % factItems.length];
    if (fact && fact.kind === 'def') {
      const distractors = shuffleWithRng(
        poolTerms.filter((t) => t.toLowerCase() !== fact.term.toLowerCase()),
        rng
      ).slice(0, count - 1);
      return {
        prompt: `Which concept is defined as: ${fact.desc}?`,
        answer: fact.term,
        choices: shuffleWithRng([fact.term, ...distractors], rng),
        excerpt: fact.excerpt,
      };
    }

    const sent = fact?.excerpt ?? safeSentences[idx % safeSentences.length];
    const candidates = (sent.match(/\b[A-Za-z][A-Za-z0-9-]{4,}\b/g) ?? []).filter(
      (w) => !STOPWORDS.has(w.toLowerCase())
    );
    const preferred = candidates.find((w) => /^[A-Z]/.test(w)) ?? candidates[0];
    const ans = preferred ?? poolTerms[idx % poolTerms.length];
    const escapedAns = ans.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const masked = sent.replace(new RegExp(`\\b${escapedAns}\\b`), '______');
    const distractors = shuffleWithRng(
      poolTerms.filter((t) => t.toLowerCase() !== ans.toLowerCase()),
      rng
    ).slice(0, count - 1);
    return {
      prompt: `Complete the key concept: "${masked}"`,
      answer: ans,
      choices: shuffleWithRng([ans, ...distractors], rng),
      excerpt: sent,
    };
  };

  const trialTypes: RoomType[] = [
    'monster_arena',
    'treasure_chamber',
    'ancient_trial',
    'archers_trial',
  ];

  // Keep 5 rooms as minimum baseline; dynamically scale up to 15 rooms for richer PDFs
  const totalRooms =
    factItems.length > 5 ? Math.min(15, factItems.length) : 5;

  // Truly random intermediate room types, always ending with boss_chamber
  const roomTypes: RoomType[] = Array.from({ length: totalRooms }, (_, i) =>
    i === totalRooms - 1
      ? 'boss_chamber'
      : trialTypes[Math.floor(rng() * trialTypes.length)]
  );

  const questions: QuestionItem[] = roomTypes.map((roomType, idx) => {
    if (roomType === 'monster_arena') {
      const mc = buildChoiceSet(idx, 4);
      return {
        id: `pdf_q_${idx + 1}`,
        index: idx,
        room_type: roomType,
        topic: 'Study Recall',
        prompt: mc.prompt,
        choices: mc.choices,
        answer: mc.answer,
        explanation: `Grounded in your PDF: "${mc.excerpt}"`,
        source_excerpt: mc.excerpt,
      };
    }

    if (roomType === 'ancient_trial') {
      const seqSource = factItems[idx % factItems.length]?.excerpt ?? safeSentences[idx % safeSentences.length];
      const seqWords = Array.from(
        new Set(
          (seqSource.match(/\b[A-Za-z][A-Za-z0-9-]{4,}\b/g) ?? []).filter(
            (w) => !STOPWORDS.has(w.toLowerCase())
          )
        )
      ).slice(0, 3);
      for (const fallback of poolTerms) {
        if (seqWords.length >= 3) break;
        if (!seqWords.some((w) => w.toLowerCase() === fallback.toLowerCase())) {
          seqWords.push(fallback);
        }
      }
      const shuffled = shuffleWithRng(seqWords, rng);
      if (shuffled.join('|') === seqWords.join('|') && shuffled.length >= 2) {
        [shuffled[0], shuffled[1]] = [shuffled[1], shuffled[0]];
      }
      return {
        id: `pdf_q_${idx + 1}`,
        index: idx,
        room_type: roomType,
        topic: 'Concept Sequence',
        prompt: `Step on the rune plates in reading order: 1. ${seqWords[0]} -> 2. ${seqWords[1]} -> 3. ${seqWords[2]}`,
        choices: shuffled,
        sequence_steps: seqWords,
        answer: seqWords,
        explanation: `Reading order from your PDF: "${seqSource}"`,
        source_excerpt: seqSource,
      };
    }

    if (roomType === 'boss_chamber') {
      const bossRoundCount = totalRooms >= 10 ? 5 : totalRooms >= 7 ? 4 : 3;
      const rounds: BossRound[] = Array.from({ length: bossRoundCount }, (_, rIdx) => {
        const mc = buildChoiceSet(idx + rIdx, 4);
        return {
          prompt: `Round ${rIdx + 1}: ${mc.prompt}`,
          choices: mc.choices,
          answer: mc.answer,
          explanation: `Verified from your PDF: "${mc.excerpt}"`,
        };
      });
      return {
        id: `pdf_q_${idx + 1}`,
        index: idx,
        room_type: roomType,
        topic: 'Final Boss Trial',
        prompt: `Defeat the Rhythm Warden in ${bossRoundCount} knowledge rounds!`,
        choices: rounds[0].choices,
        answer: rounds[0].answer,
        boss_rounds: rounds,
        explanation: rounds[0].explanation,
        source_excerpt: rounds[0].explanation,
      };
    }

    const mc = buildChoiceSet(idx, 4);
    return {
      id: `pdf_q_${idx + 1}`,
      index: idx,
      room_type: roomType,
      topic: roomType === 'treasure_chamber' ? 'Treasure Trial' : 'Precision Trial',
      prompt: mc.prompt,
      choices: mc.choices,
      answer: mc.answer,
      explanation: `Grounded in your PDF: "${mc.excerpt}"`,
      source_excerpt: mc.excerpt,
    };
  });

  return { filename, seed, questions };
}

const MC_ROOM_TYPES: RoomType[] = [
  'monster_arena',
  'treasure_chamber',
  'archers_trial',
];

/**
 * Produces a truly randomized dungeon room order for a new run:
 * - Shuffles all intermediate questions using Fisher-Yates
 * - Randomly assigns compatible trial room types (keeping sequence rooms as ancient_trial)
 * - Always keeps boss_chamber as the final room
 */
export function randomizeDatasetRooms(
  dataset: DungeonDataset,
  rng: () => number = Math.random
): DungeonDataset {
  const fitsTargets = (q: QuestionItem) =>
    [...q.choices, String(q.answer)].every(value => value.trim().split(/\s+/).length <= 10);
  if (dataset.questions.length <= 1) {
    const q = dataset.questions[0];
    if (q?.room_type === 'archers_trial' && !fitsTargets(q)) {
      return { ...dataset, questions: [{ ...q, room_type: 'monster_arena' }] };
    }
    return dataset;
  }

  const bossIdx = dataset.questions.findIndex((q) => q.room_type === 'boss_chamber');
  const resolvedBossIdx = bossIdx >= 0 ? bossIdx : dataset.questions.length - 1;
  const bossQuestion = dataset.questions[resolvedBossIdx];
  const intermediate = dataset.questions.filter((_, i) => i !== resolvedBossIdx);

  const shuffled = shuffleWithRng(intermediate, rng).map((q, idx) => {
    const isSequence =
      q.room_type === 'ancient_trial' ||
      (Array.isArray(q.sequence_steps) && q.sequence_steps.length > 0);
    const nextRoomType: RoomType = isSequence
      ? 'ancient_trial'
      : MC_ROOM_TYPES[Math.floor(rng() * MC_ROOM_TYPES.length)];

    return {
      ...q,
      index: idx,
      room_type: nextRoomType === 'archers_trial' && !fitsTargets(q)
        ? 'monster_arena' as const : nextRoomType,
      choices: shuffleWithRng(q.choices, rng),
    };
  });

  const finalQuestions: QuestionItem[] = [
    ...shuffled,
    {
      ...bossQuestion,
      index: shuffled.length,
      room_type: 'boss_chamber',
    },
  ];

  return {
    ...dataset,
    questions: finalQuestions,
  };
}
