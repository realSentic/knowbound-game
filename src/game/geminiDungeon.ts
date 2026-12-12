import type { DungeonDataset, RoomType } from './types';

const trialTypes: RoomType[] = ['monster_arena', 'treasure_chamber', 'archers_trial'];

function requiredText(value: unknown): string {
  if (typeof value !== 'string' || !value.trim()) {
    throw new Error('Gemini returned an incomplete question.');
  }
  return value.trim();
}

export function readStudyQuestions(value: unknown) {
  const questions = (value as { questions?: unknown } | null)?.questions;
  if (!Array.isArray(questions) || questions.length < 1 || questions.length > 17) {
    throw new Error('Gemini did not return enough validated questions for a dungeon.');
  }

  const prompts = new Set<string>();
  return questions.map((question: unknown) => {
    if (!question || typeof question !== 'object') {
      throw new Error('Gemini returned an invalid question.');
    }
    const item = question as Record<string, unknown>;
    const prompt = requiredText(item.prompt);
    const normalizedPrompt = prompt.toLowerCase().replace(/\s+/g, ' ');
    if (prompts.has(normalizedPrompt)) throw new Error('Gemini returned duplicate questions.');
    prompts.add(normalizedPrompt);

    const answer = requiredText(item.answer);
    const choices = Array.isArray(item.choices) ? item.choices.map(requiredText) : [];
    if (choices.length !== 4 || new Set(choices.map(choice => choice.toLowerCase())).size !== 4 ||
        choices.filter(choice => choice === answer).length !== 1) {
      throw new Error('Gemini returned a question without four distinct choices and one matching answer.');
    }

    return {
      prompt,
      choices,
      answer,
      topic: requiredText(item.topic),
      explanation: requiredText(item.explanation),
      source_excerpt: requiredText(item.source_excerpt),
    };
  });
}

export function readStudyDeck(value: unknown) {
  const questions = readStudyQuestions(value);
  const sequences = (value as { sequence_questions?: unknown }).sequence_questions;
  if (sequences !== undefined && !Array.isArray(sequences)) {
    throw new Error('Gemini returned an invalid list of sequence questions.');
  }

  const sequence_questions = (sequences ?? []).map((question: unknown) => {
    if (!question || typeof question !== 'object') {
      throw new Error('Gemini returned an invalid sequence question.');
    }
    const item = question as Record<string, unknown>;
    const steps = Array.isArray(item.steps) ? item.steps.map(requiredText) : [];
    const distinct = new Set(steps.map((step) => step.toLowerCase().replace(/\s+/g, ' ')));
    if (steps.length < 2 || distinct.size !== steps.length) {
      throw new Error('Gemini returned a sequence without at least two distinct steps.');
    }

    return {
      steps,
      topic: requiredText(item.topic),
      prompt: requiredText(item.prompt),
      explanation: requiredText(item.explanation),
      source_excerpt: requiredText(item.source_excerpt),
    };
  });
  if (questions.length < 7 && sequence_questions.length === 0) {
    throw new Error('Gemini did not return enough validated questions for a dungeon.');
  }
  return { questions, sequence_questions };
}

export function buildGeminiDungeon(value: unknown, filename: string, seed: number): DungeonDataset {
  const { questions: studyQuestions, sequence_questions } = readStudyDeck(value);
  const bossCount = studyQuestions.length >= 14 ? 5 : studyQuestions.length >= 10 ? 4 : 3;
  const trials = studyQuestions.slice(0, -bossCount);
  const bossRounds = studyQuestions.slice(-bossCount);
  const firstRound = bossRounds[0];
  const bossIndex = trials.length + sequence_questions.length;

  return {
    filename,
    seed,
    questions: [
      ...trials.map((question, index) => ({
        ...question,
        id: `pdf_q_${index + 1}`,
        index,
        room_type: trialTypes[index % trialTypes.length],
      })),
      ...sequence_questions.map(({ steps, ...question }, offset) => ({
        ...question,
        id: `pdf_sequence_${offset + 1}`,
        index: trials.length + offset,
        room_type: 'ancient_trial' as const,
        choices: [...steps.slice(1), steps[0]],
        answer: [...steps],
        sequence_steps: steps,
      })),
      {
        ...firstRound,
        id: `pdf_q_${bossIndex + 1}`,
        index: bossIndex,
        room_type: 'boss_chamber',
        topic: 'Final Boss Trial',
        prompt: `Defeat the Rhythm Warden in ${bossRounds.length} knowledge ${bossRounds.length === 1 ? 'round' : 'rounds'}!`,
        boss_rounds: bossRounds,
      },
    ],
  };
}

