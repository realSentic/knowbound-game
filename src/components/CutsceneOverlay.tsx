import React from 'react';

interface CutsceneOverlayProps {
  mode: 'start' | 'boss' | null;
  deckName: string;
  firstRoomLabel: string;
  totalRooms: number;
}

export const CutsceneOverlay: React.FC<CutsceneOverlayProps> = ({
  mode,
  deckName,
  firstRoomLabel,
  totalRooms,
}) => {
  if (!mode) return null;

  if (mode === 'start') {
    return (
      <div
        role="status"
        aria-live="polite"
        data-testid="start-cutscene"
        className="pointer-events-none fixed inset-0 z-30 flex flex-col justify-between"
      >
        <div className="animate-cutscene-bar-top h-16 border-b-4 border-[#fde047] bg-[#090514] sm:h-20" />

        <div className="flex flex-col items-center justify-center px-4">
          <div className="animate-cutscene-slam fnf-box flex max-w-lg flex-col items-center gap-2 bg-[#4c1d95]/95 px-8 py-6 text-center">
            <span className="rounded-lg border-[3px] border-[#090514] bg-[#22d3ee] px-3 py-0.5 text-xs font-black uppercase tracking-widest text-[#090514]">
              Dungeon Run Starting
            </span>
            <h2 className="fnf-outline-text font-cartoon text-3xl font-bold tracking-wide sm:text-4xl">
              ENTERING THE DUNGEON!
            </h2>
            <p className="fnf-outline-sm font-cartoon text-base font-bold text-[#fde047]">
              {deckName} · {totalRooms} Random Rooms
            </p>
            <p className="text-xs font-black uppercase tracking-wider text-[#4ade80]">
              First Trial: {firstRoomLabel}
            </p>
            <div className="mt-2 h-3 w-full overflow-hidden rounded-full border-[3px] border-[#090514] bg-[#1e0836]">
              <div className="animate-cutscene-fill-start h-full bg-[#fde047]" />
            </div>
          </div>
        </div>

        <div className="animate-cutscene-bar-bottom h-16 border-t-4 border-[#fde047] bg-[#090514] sm:h-20" />
      </div>
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      data-testid="boss-cutscene"
      className="pointer-events-none fixed inset-0 z-30 flex flex-col justify-between"
    >
      <div className="animate-cutscene-bar-top flex h-16 items-center justify-center border-b-4 border-[#ec4899] bg-[#090514] sm:h-20">
        <span className="fnf-outline-sm font-cartoon text-lg font-bold tracking-widest text-[#fde047] sm:text-xl">
          FINAL BOSS ENCOUNTER
        </span>
      </div>

      <div />

      <div className="animate-cutscene-bar-bottom flex flex-col items-center gap-2 border-t-4 border-[#ec4899] bg-[#090514] px-4 py-4">
        <div className="animate-cutscene-slam flex flex-col items-center gap-1 text-center">
          <h2 className="fnf-outline-text font-cartoon text-3xl font-bold tracking-wider sm:text-4xl">
            THE RHYTHM WARDEN AWAKENS!
          </h2>
          <p className="text-xs font-black uppercase tracking-widest text-[#ec4899]">
            Final Knowledge Duel Beginning...
          </p>
          <div className="mt-1 h-2.5 w-64 overflow-hidden rounded-full border-2 border-[#fde047] bg-[#240747]">
            <div className="animate-cutscene-fill-boss h-full bg-[#ec4899]" />
          </div>
        </div>
      </div>
    </div>
  );
};
