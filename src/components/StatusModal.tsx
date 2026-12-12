import React from 'react';
import { RunStats } from '../game/types';

interface StatusModalProps {
  mode: 'paused' | 'gameover';
  stats: RunStats | null;
  onResume: () => void;
  onRestart: () => void;
  onBackToTitle: () => void;
}

export const StatusModal: React.FC<StatusModalProps> = ({
  mode,
  stats,
  onResume,
  onRestart,
  onBackToTitle,
}) => {
  const isVictory = mode === 'gameover' && stats?.victory;
  const heading =
    mode === 'paused'
      ? 'Game Paused'
      : isVictory
      ? 'Dungeon Cleared!'
      : 'Defeated!';

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={heading}
      className="fixed inset-0 z-30 flex items-center justify-center bg-[#090514]/80 p-4"
    >
      <div className="fnf-box flex w-full max-w-md flex-col gap-5 bg-[#4c1d95] p-7 text-center">
        <h2 className="fnf-outline-text font-cartoon text-4xl font-bold">
          {heading}
        </h2>

        {mode === 'gameover' && stats && (
          <div className="grid grid-cols-2 gap-3 text-left">
            <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
              <span className="text-xs font-black uppercase text-[#facc15]">Score</span>
              <p className="font-mono-num fnf-outline-sm text-2xl font-extrabold text-[#fde047]">
                {stats.score}
              </p>
            </div>
            <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
              <span className="text-xs font-black uppercase text-[#facc15]">Best</span>
              <p className="font-mono-num fnf-outline-sm text-2xl font-extrabold text-[#fde047]">
                {stats.bestScore}
              </p>
            </div>
            <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
              <span className="text-xs font-black uppercase text-[#facc15]">Rooms</span>
              <p className="font-mono-num fnf-outline-sm text-xl font-extrabold text-[#fde047]">
                {stats.roomsCleared} / {stats.totalRooms}
              </p>
            </div>
            <div className="rounded-xl border-[3px] border-[#090514] bg-[#2e1065] p-3">
              <span className="text-xs font-black uppercase text-[#facc15]">Time</span>
              <p className="font-mono-num fnf-outline-sm text-xl font-extrabold text-[#fde047]">
                {Math.round(stats.elapsedSeconds)}s
              </p>
            </div>
          </div>
        )}

        <div className="flex flex-col gap-3">
          {mode === 'paused' && (
            <button
              type="button"
              onClick={onResume}
              className="fnf-btn rounded-xl bg-[#facc15] px-5 py-3 font-cartoon text-xl font-bold text-[#090514]"
            >
              Resume
            </button>
          )}

          <button
            type="button"
            data-start={mode === 'gameover' ? 'true' : undefined}
            onClick={onRestart}
            className="fnf-btn rounded-xl bg-[#facc15] px-5 py-3 font-cartoon text-xl font-bold text-[#090514]"
          >
            {mode === 'paused' ? 'Restart Dungeon' : isVictory ? 'Play Again' : 'Try Again'}
          </button>

          <button
            type="button"
            onClick={onBackToTitle}
            className="fnf-btn rounded-xl bg-[#581c87] px-5 py-3 font-cartoon text-lg font-bold text-[#fde047]"
          >
            Title Screen
          </button>
        </div>
      </div>
    </div>
  );
};
