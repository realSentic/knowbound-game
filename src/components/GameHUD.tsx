import React, { useRef, useState } from 'react';
import { Volume2, VolumeX, Pause, RotateCcw, Music2, ExternalLink } from 'lucide-react';
import type { Hero } from '../game/heroes';
import { HudSnapshot } from '../game/types';

interface GameHUDProps {
  hud: HudSnapshot;
  hero: Hero;
  muted: boolean;
  musicVolume: number;
  sfxVolume: number;
  customTrackName: string | null;
  onToggleMute: () => void;
  onMusicVolumeChange: (val: number) => void;
  onSfxVolumeChange: (val: number) => void;
  onLoadPixabayAudio: (file: File) => void;
  onClearPixabayAudio: () => void;
  onPause: () => void;
  onRestart: () => void;
}

export const GameHUD: React.FC<GameHUDProps> = ({
  hud,
  hero,
  muted,
  musicVolume,
  sfxVolume,
  customTrackName,
  onToggleMute,
  onMusicVolumeChange,
  onSfxVolumeChange,
  onLoadPixabayAudio,
  onClearPixabayAudio,
  onPause,
  onRestart,
}) => {
  const [audioMenuOpen, setAudioMenuOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);
  const hpPct = Math.max(0, Math.min(100, (hud.hp / Math.max(1, hud.maxHp)) * 100));

  return (
    <div className="pointer-events-none fixed inset-0 z-10 flex flex-col justify-between p-2 sm:p-4">
      {/* Top Row: Left Stats | Center Question Clue | Right Utility Controls */}
      <div className="flex flex-wrap items-start justify-between gap-2 sm:flex-nowrap sm:gap-4">
        {/* Top-Left Player Vitality & Score */}
        <div className="pointer-events-auto fnf-box order-1 flex min-w-[175px] flex-col gap-1.5 bg-[#4c1d95]/95 px-3 py-2 sm:min-w-[230px] sm:gap-2 sm:px-4 sm:py-3">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-xs font-black uppercase tracking-wider text-[#fde047]">
              Vitality
            </span>
            <span className="font-mono-num fnf-outline-sm text-sm font-extrabold text-[#fde047] sm:text-base">
              {hud.hp} / {hud.maxHp}
            </span>
          </div>
          <div className="h-3.5 w-full overflow-hidden rounded-full border-[3px] border-[#090514] bg-[#1e0836] sm:h-4">
            <div
              className={`h-full transition-all duration-150 ${
                hpPct > 35 ? 'bg-[#4ade80]' : 'bg-[#ef4444]'
              }`}
              style={{ width: `${hpPct}%` }}
            />
          </div>

          <div className="flex items-center justify-between pt-0.5 text-xs font-black text-[#fde047] sm:text-sm">
            <span className="font-mono-num fnf-outline-sm">
              SCORE {hud.score}
            </span>
            <span className="font-mono-num text-[11px] text-[#facc15] sm:text-xs">
              {hud.combo > 1 ? `${hud.combo}x COMBO` : hud.dashReady ? 'DASH READY' : 'DASHING'}
            </span>
          </div>
          <div className="text-xs font-bold" style={{ color: hero.color }}>
            {hero.name} · [Q] {hero.ability} · {hud.abilityReady ? 'Ready' : 'Recharging'}
          </div>
        </div>

        {/* Top-Center Compact Room & Question Clue */}
        <div className="fnf-box-dark order-3 mx-auto flex w-full max-w-[540px] flex-col items-center gap-1 bg-[#2e1065]/95 px-3 py-2 text-center sm:order-2 sm:w-auto sm:flex-1 sm:px-5 sm:py-2.5">
          <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] font-black uppercase tracking-wider text-[#facc15] sm:gap-2 sm:text-xs">
            <span>{hud.roomTitle}</span>
            <span aria-hidden="true">·</span>
            <span className="font-mono-num">
              {hud.roomIndex + 1} / {hud.totalRooms}
            </span>
            {hud.roomType === 'monster_arena' && hud.enemyHp > 0 && (
              <>
                <span aria-hidden="true">·</span>
                <span className="font-mono-num text-[#fde047]">
                  BEAST {hud.enemyHp}/{hud.enemyMaxHp}
                </span>
              </>
            )}
            {hud.roomCleared && hud.roomType !== 'boss_chamber' && (
              <>
                <span aria-hidden="true">·</span>
                <span className="text-[#4ade80]">DOOR OPEN</span>
              </>
            )}
          </div>
          <p className="fnf-outline-sm line-clamp-2 font-cartoon text-sm font-bold leading-snug text-[#fde047] sm:text-base">
            {hud.prompt}
          </p>
        </div>

        {/* Top-Right Compact Utility Buttons */}
        <div className="pointer-events-auto relative order-2 flex items-center gap-1.5 sm:order-3 sm:gap-2">
          <button
            type="button"
            tabIndex={-1}
            aria-label={muted ? 'Unmute audio' : 'Mute audio'}
            onClick={(e) => {
              e.currentTarget.blur();
              onToggleMute();
            }}
            className="fnf-btn flex h-10 w-10 items-center justify-center rounded-xl bg-[#581c87] text-[#fde047] sm:h-11 sm:w-11"
          >
            {muted ? <VolumeX className="h-5 w-5" /> : <Volume2 className="h-5 w-5" />}
          </button>

          <button
            type="button"
            tabIndex={-1}
            aria-label="Music and Pixabay audio settings"
            onClick={(e) => {
              e.currentTarget.blur();
              setAudioMenuOpen((v) => !v);
            }}
            className="fnf-btn flex h-10 w-10 items-center justify-center rounded-xl bg-[#581c87] text-[#fde047] sm:h-11 sm:w-11"
          >
            <Music2 className="h-5 w-5" />
          </button>

          <button
            type="button"
            tabIndex={-1}
            aria-label="Pause game"
            onClick={(e) => {
              e.currentTarget.blur();
              onPause();
            }}
            className="fnf-btn flex h-10 w-10 items-center justify-center rounded-xl bg-[#581c87] text-[#fde047] sm:h-11 sm:w-11"
          >
            <Pause className="h-5 w-5" />
          </button>

          <button
            type="button"
            tabIndex={-1}
            aria-label="Restart dungeon"
            onClick={(e) => {
              e.currentTarget.blur();
              onRestart();
            }}
            className="fnf-btn flex h-10 w-10 items-center justify-center rounded-xl bg-[#581c87] text-[#fde047] sm:h-11 sm:w-11"
          >
            <RotateCcw className="h-5 w-5" />
          </button>

          {audioMenuOpen && (
            <div className="fnf-box absolute right-0 top-14 z-30 flex w-72 flex-col gap-3 bg-[#3b0764] p-4">
              <div className="flex items-center justify-between">
                <span className="font-cartoon text-base font-bold text-[#fde047]">
                  Audio & Pixabay Music
                </span>
                <button
                  type="button"
                  onClick={() => setAudioMenuOpen(false)}
                  className="text-xs font-black text-[#fde047] underline"
                >
                  Close
                </button>
              </div>

              <label className="flex flex-col gap-1 text-xs font-extrabold text-[#fde047]">
                <span>Music Volume ({Math.round(musicVolume * 100)}%)</span>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={musicVolume}
                  onChange={(e) => onMusicVolumeChange(Number(e.target.value))}
                  className="accent-[#fde047]"
                />
              </label>

              <label className="flex flex-col gap-1 text-xs font-extrabold text-[#fde047]">
                <span>SFX Volume ({Math.round(sfxVolume * 100)}%)</span>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={sfxVolume}
                  onChange={(e) => onSfxVolumeChange(Number(e.target.value))}
                  className="accent-[#fde047]"
                />
              </label>

              <div className="flex flex-col gap-2 border-t-2 border-[#090514] pt-2">
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  className="fnf-btn rounded-xl bg-[#facc15] px-3 py-2 text-xs font-black text-[#090514]"
                >
                  {customTrackName ? `Loaded: ${customTrackName}` : 'Load Downloaded Pixabay MP3'}
                </button>
                {customTrackName && (
                  <button
                    type="button"
                    onClick={onClearPixabayAudio}
                    className="text-xs font-bold text-[#fde047] underline"
                  >
                    Switch Back to Arcade Synth Beat
                  </button>
                )}
                <a
                  href="https://pixabay.com/music/search/arcade%20game/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-center gap-1 text-xs font-extrabold text-[#fde047] hover:underline"
                >
                  <span>Browse Royalty-Free Pixabay Audio</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <input
                  ref={fileRef}
                  type="file"
                  accept="audio/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) onLoadPixabayAudio(f);
                  }}
                />
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Toast & Control Hint */}
      <div className="flex flex-col items-center gap-2">
        {hud.toastText && (
          <div
            role="status"
            className={`fnf-box px-5 py-2 text-center font-cartoon text-base font-bold text-[#fde047] ${
              hud.toastTone === 'good'
                ? 'bg-[#15803d]'
                : hud.toastTone === 'bad'
                ? 'bg-[#b91c1c]'
                : 'bg-[#581c87]'
            }`}
          >
            <span className="fnf-outline-sm">{hud.toastText}</span>
          </div>
        )}
        <p className="fnf-outline-sm text-center font-cartoon text-xs font-bold tracking-wide text-[#fde047]">
          WASD Move · Left Click Attack / Shoot · Space Dash · Q Ability · E Interact · M Mute · P Pause
        </p>
      </div>
    </div>
  );
};
