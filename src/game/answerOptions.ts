export function getAnswerOptions(choices: readonly string[], answer: string) {
  const limit = 4;
  const answerLabel = answer.trim();
  const answerKey = answerLabel.toLowerCase();
  const seen = new Set<string>();
  const options: { label: string; correct: boolean }[] = [];

  for (const choice of choices) {
    const label = choice.trim();
    const key = label.toLowerCase();
    if (!label || seen.has(key)) continue;
    seen.add(key);
    options.push({ label, correct: key === answerKey });
  }

  const displayed = options.slice(0, limit);
  if (!displayed.some((option) => option.correct)) {
    // Preserve the authored answer even when an older deck omits it from choices.
    const correct = options.find((option) => option.correct) ?? { label: answerLabel, correct: true };
    displayed.splice(limit - 1, 1, correct);
  }

  return displayed;
}
