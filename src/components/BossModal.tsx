import { getAnswerOptions } from '../game/answerOptions';
import React, { useState } from 'react';
import { BossRound } from '../game/types';

interface BossModalProps {
  open: boolean;
  bossHp: number;
  bossMaxHp: number;
  playerHp: number;
  playerMaxHp: number;
  round: BossRound;
  onCorrect: () => void;
  onWrong: () => void;
  onClose: () => void;
}

export const BossModal: React.FC<BossModalProps> = ({
  open,
  bossHp,
  bossMaxHp,
  playerHp,
  playerMaxHp,
  round,
  onCorrect,
  onWrong,
  onClose,
}) => {
  const [feedback, setFeedback] = useState<string>(
    'Select the correct answer to strike the Rhythm Warden!'
  );

  if (!open) return null;

  const handleSelect = (correct: boolean) => {
    if (correct) {
      setFeedback(`Direct Hit! ${round.explanation}`);
      onCorrect();
    } else {
      setFeedback('Wrong answer! The Rhythm Warden slams you for -20 HP!');
      onWrong();
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Rhythm Warden Boss Battle"
      className="fixed inset-0 z-30 flex items-center justify-center bg-[#090514]/80 p-4"
    >
      <div className="fnf-box flex w-full max-w-2xl flex-col gap-4 bg-[#4c1d95] p-6">
        <div className="flex items-center justify-between gap-4">
          <h2 className="fnf-outline-text font-cartoon text-2xl font-bold">
            Guardian&apos;s Chamber · Boss Battle
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="fnf-btn rounded-xl bg-[#581c87] px-3 py-1.5 font-cartoon text-sm font-bold text-[#fde047]"
          >
            Close
          </button>
        </div>

        {/* Boss vs Player HP */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
            <div className="flex justify-between text-xs font-black text-[#fde047]">
              <span>BOSS HP</span>
              <span className="font-mono-num">
                {bossHp} / {bossMaxHp}
              </span>
            </div>
            <div className="mt-1.5 h-3.5 w-full overflow-hidden rounded-full border-2 border-[#090514] bg-[#1e0836]">
              <div
                className="h-full bg-[#ec4899] transition-all duration-150"
                style={{ width: `${(bossHp / Math.max(1, bossMaxHp)) * 100}%` }}
              />
            </div>
          </div>

          <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
            <div className="flex justify-between text-xs font-black text-[#fde047]">
              <span>YOUR HP</span>
              <span className="font-mono-num">
                {playerHp} / {playerMaxHp}
              </span>
            </div>
            <div className="mt-1.5 h-3.5 w-full overflow-hidden rounded-full border-2 border-[#090514] bg-[#1e0836]">
              <div
                className="h-full bg-[#4ade80] transition-all duration-150"
                style={{ width: `${(playerHp / Math.max(1, playerMaxHp)) * 100}%` }}
              />
            </div>
          </div>
        </div>

        <p className="fnf-outline-sm font-cartoon text-lg font-bold text-[#fde047]">
          {round.prompt}
        </p>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {getAnswerOptions(round.choices, round.answer).map(({ label: choice, correct }) => (
            <button
              key={choice}
              type="button"
              onClick={() => handleSelect(correct)}
              className="fnf-btn rounded-xl bg-[#7e22ce] px-4 py-3 text-left font-cartoon text-base font-bold text-[#fde047] hover:bg-[#9333ea]"
            >
              {choice}
            </button>
          ))}
        </div>

        <p className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] px-4 py-2.5 text-sm font-extrabold text-[#fde047]">
          {feedback}
        </p>
      </div>
    </div>
  );
};
