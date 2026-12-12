import { useCallback, useEffect, useState } from 'react';
import { soundEngine } from './audio/soundEngine';
import { BossModal } from './components/BossModal';
import { CutsceneOverlay } from './components/CutsceneOverlay';
import { GameCanvas } from './components/GameCanvas';
import { GameHUD } from './components/GameHUD';
import { StatusModal } from './components/StatusModal';
import { CharacterSelection } from './components/CharacterSelection';
import { HEROES, type Hero } from './game/heroes';
import { TitleScreen } from './components/TitleScreen';
import { DEFAULT_DATASET } from './game/defaultQuestions';
import { randomizeDatasetRooms } from './game/pdfQuestionEngine';
import { DungeonDataset, GameState, HudSnapshot, RoomType, RunStats } from './game/types';

function readInitialBestScore(): number {
  try {
    const raw = window.localStorage.getItem('knowbound_best_score');
    const parsed = raw ? Number(raw) : 0;
    return Number.isFinite(parsed) ? parsed : 0;
  } catch {
    return 0;
  }
}

function isAutostartEnabled(): boolean {
  if (typeof window === 'undefined') return false;
  return new URLSearchParams(window.location.search).get('autostart') === '1';
}

function getAutostartRoom(): number {
  if (typeof window === 'undefined') return 0;
  const params = new URLSearchParams(window.location.search);
  if (params.get('autostart') !== '1') return 0;
  const parsed = Number(params.get('room') ?? '0');
  return Number.isFinite(parsed) && parsed >= 0 ? Math.floor(parsed) : 0;
}

export default function App() {
  const [dataset, setDataset] = useState<DungeonDataset>(DEFAULT_DATASET);
  const [gameState, setGameState] = useState<GameState>(() =>
    isAutostartEnabled() ? 'playing' : 'title'
  );
  const [hero, setHero] = useState<Hero>(HEROES[0]);
  const [runKey, setRunKey] = useState<number>(1);
  const [bestScore, setBestScore] = useState<number>(readInitialBestScore);
  const [runStats, setRunStats] = useState<RunStats | null>(null);

  const [muted, setMuted] = useState<boolean>(false);
  const [musicVolume, setMusicVolume] = useState<number>(() => soundEngine.getMusicVolume());
  const [sfxVolume, setSfxVolume] = useState<number>(() => soundEngine.getSfxVolume());
  const [customTrackName, setCustomTrackName] = useState<string | null>(null);

  const [bossModalOpen, setBossModalOpen] = useState<boolean>(false);
  const [bossCutsceneActive, setBossCutsceneActive] = useState<boolean>(false);
  const [bossHp, setBossHp] = useState<number>(3);
  const [bossMaxHp, setBossMaxHp] = useState<number>(3);
  const [bossRoundIndex, setBossRoundIndex] = useState<number>(0);
  const [bossAdvanceSignal, setBossAdvanceSignal] = useState<number>(0);
  const [bossWrongSignal, setBossWrongSignal] = useState<number>(0);

  const [hud, setHud] = useState<HudSnapshot>(() => ({
    hp: 100,
    maxHp: 100,
    score: 0,
    combo: 0,
    roomIndex: 0,
    totalRooms: DEFAULT_DATASET.questions.length,
    roomType: 'monster_arena',
    roomTitle: 'Room 1 · Monster Arena',
    prompt: DEFAULT_DATASET.questions[0].prompt,
    roomCleared: false,
    carryingOrb: false,
    enemyHp: 120,
    enemyMaxHp: 120,
    enemyEnraged: false,
    dashReady: true,
    abilityReady: true,
    dashCooldownRatio: 1,
    toastText: 'Left Click to attack! Dodge the monster telegraphs with Space.',
    toastTone: 'info',
    elapsedSeconds: 0,
    bossPromptActive: false,
  }));

  useEffect(() => {
    document.body.dataset.state = gameState;
    if (gameState === 'title') {
      soundEngine.setTheme('title');
      setBossCutsceneActive(false);
    } else if (gameState === 'intro') {
      soundEngine.setTheme('dungeon');
      soundEngine.startMusicLoop();
      const timer = window.setTimeout(() => {
        document.body.dataset.state = 'playing';
        setGameState('playing');
      }, 1700);
      return () => window.clearTimeout(timer);
    } else if (gameState === 'paused') {
      soundEngine.stopMusicLoop();
    } else if (gameState === 'playing') {
      soundEngine.setTheme('dungeon');
      soundEngine.startMusicLoop();
    } else if (gameState === 'gameover') {
      setBossCutsceneActive(false);
    }
  }, [gameState]);

  const openCharacterSelection = useCallback(() => {
    soundEngine.unlock();
    setGameState('character_select');
  }, []);

  const startRun = useCallback((selectedHero: Hero) => {
    setHero(selectedHero);
    setHud((previous) => ({
      ...previous, hp: selectedHero.health, maxHp: selectedHero.health, abilityReady: true,
    }));
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
    soundEngine.unlock();
    soundEngine.setTheme('dungeon');
    soundEngine.playSfx('pickup');
    setBossModalOpen(false);
    setBossCutsceneActive(false);
    setRunStats(null);
    setDataset((prev) => randomizeDatasetRooms(prev));
    setRunKey((k) => k + 1);
    document.body.dataset.state = 'intro';
    setGameState('intro');
  }, []);

  const restartGame = useCallback(() => {
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
    soundEngine.unlock();
    soundEngine.setTheme('dungeon');
    setBossModalOpen(false);
    setBossCutsceneActive(false);
    setRunStats(null);
    setDataset((prev) => randomizeDatasetRooms(prev));
    setRunKey((k) => k + 1);
    document.body.dataset.state = 'playing';
    setGameState('playing');
  }, []);

  const handleToggleMute = useCallback(() => {
    const next = soundEngine.toggleMute();
    setMuted(next);
  }, []);

  const handleLoadPixabayAudio = useCallback((file: File) => {
    soundEngine.unlock();
    soundEngine.loadCustomPixabayFile(file);
    setCustomTrackName(file.name);
  }, []);

  const handleClearPixabayAudio = useCallback(() => {
    soundEngine.clearCustomTrack();
    setCustomTrackName(null);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      if (gameState === 'title') {
        if (k === 'enter' || k === ' ') {
          const activeTag = document.activeElement?.tagName;
          if (activeTag !== 'INPUT' && activeTag !== 'BUTTON') {
            e.preventDefault();
            openCharacterSelection();
          }
        }
        return;
      }

      if (gameState === 'character_select') {
        if (k === 'escape') setGameState('title');
        return;
      }
      if (gameState === 'intro') return;

      if (k === 'm') {
        handleToggleMute();
        return;
      }

      if (k === 'escape' || k === 'p') {
        if (bossModalOpen) {
          setBossModalOpen(false);
          return;
        }
        if (gameState === 'playing') {
          setGameState('paused');
        } else if (gameState === 'paused') {
          setGameState('playing');
        }
        return;
      }

      if (k === 'r' && (gameState === 'playing' || gameState === 'paused')) {
        restartGame();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [gameState, bossModalOpen, openCharacterSelection, restartGame, handleToggleMute]);

  const handleFinishRun = useCallback((stats: RunStats) => {
    setBossModalOpen(false);
    setRunStats(stats);
    setBestScore((prev) => {
      const next = Math.max(prev, stats.bestScore);
      try {
        window.localStorage.setItem('knowbound_best_score', String(next));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
    document.body.dataset.state = 'gameover';
    setGameState('gameover');
  }, []);

  const bossQuestion = dataset.questions.find((q) => q.room_type === 'boss_chamber') ??
    dataset.questions[dataset.questions.length - 1];
  const bossRounds = bossQuestion?.boss_rounds ?? [
    {
      prompt: bossQuestion?.prompt ?? 'Final Knowledge Trial',
      choices: bossQuestion?.choices ?? ['Option A', 'Option B', 'Option C', 'Option D'],
      answer: String(bossQuestion?.answer ?? 'Option A'),
      explanation: bossQuestion?.explanation ?? '',
    },
  ];
  const activeBossRound = bossRounds[Math.min(bossRoundIndex, bossRounds.length - 1)];

  const formatRoomTypeLabel = (rt?: RoomType): string => {
    switch (rt) {
      case 'monster_arena':
        return 'Monster Arena';
      case 'treasure_chamber':
        return 'Treasure Chamber';
      case 'ancient_trial':
        return 'Ancient Trial';
      case 'archers_trial':
        return "Archer's Trial";
      case 'boss_chamber':
        return "Guardian's Chamber";
      default:
        return 'Monster Arena';
    }
  };

  const cutsceneMode =
    gameState === 'intro'
      ? 'start'
      : bossCutsceneActive && gameState === 'playing'
      ? 'boss'
      : null;

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-[#240747]">
      <GameCanvas
        gameState={gameState}
        hero={hero}
        dataset={dataset}
        runKey={runKey}
        initialRoom={getAutostartRoom()}
        bossModalOpen={bossModalOpen}
        bossRoundAdvanceSignal={bossAdvanceSignal}
        bossWrongSignal={bossWrongSignal}
        onHudUpdate={setHud}
        onBossCutsceneChange={setBossCutsceneActive}
        onOpenBossModal={(hpLeft, roundIdx) => {
          setBossHp(hpLeft);
          setBossMaxHp(bossRounds.length);
          setBossRoundIndex(roundIdx);
          setBossModalOpen(true);
        }}
        onFinishRun={handleFinishRun}
        bestScore={bestScore}
      />

      {gameState === 'title' && (
        <TitleScreen
          dataset={dataset}
          onDatasetLoaded={(next) => setDataset(next)}
          onStartGame={openCharacterSelection}
        />
      )}

      {gameState === 'character_select' && (
        <CharacterSelection initialHero={hero} onConfirm={startRun} onBack={() => setGameState('title')} />
      )}

      {gameState === 'playing' && !bossCutsceneActive && (
        <GameHUD
          hud={hud}
          hero={hero}
          muted={muted}
          musicVolume={musicVolume}
          sfxVolume={sfxVolume}
          customTrackName={customTrackName}
          onToggleMute={handleToggleMute}
          onMusicVolumeChange={(v) => {
            soundEngine.setMusicVolume(v);
            setMusicVolume(v);
          }}
          onSfxVolumeChange={(v) => {
            soundEngine.setSfxVolume(v);
            setSfxVolume(v);
          }}
          onLoadPixabayAudio={handleLoadPixabayAudio}
          onClearPixabayAudio={handleClearPixabayAudio}
          onPause={() => setGameState('paused')}
          onRestart={restartGame}
        />
      )}

      <CutsceneOverlay
        mode={cutsceneMode}
        deckName={dataset.filename}
        firstRoomLabel={formatRoomTypeLabel(dataset.questions[0]?.room_type)}
        totalRooms={dataset.questions.length}
      />

      <BossModal
        open={bossModalOpen && gameState === 'playing'}
        bossHp={bossHp}
        bossMaxHp={bossMaxHp}
        playerHp={hud.hp}
        playerMaxHp={hud.maxHp}
        round={activeBossRound}
        onCorrect={() => {
          setBossAdvanceSignal((n) => n + 1);
          const nextHp = Math.max(0, bossHp - 1);
          setBossHp(nextHp);
          setBossRoundIndex((r) => r + 1);
          if (nextHp <= 0) {
            setBossModalOpen(false);
          }
        }}
        onWrong={() => {
          setBossWrongSignal((n) => n + 1);
        }}
        onClose={() => setBossModalOpen(false)}
      />

      {(gameState === 'paused' || gameState === 'gameover') && (
        <StatusModal
          mode={gameState}
          stats={runStats}
          onResume={() => setGameState('playing')}
          onRestart={restartGame}
          onBackToTitle={() => {
            setBossModalOpen(false);
            setBossCutsceneActive(false);
            document.body.dataset.state = 'title';
            setGameState('title');
          }}
        />
      )}
    </div>
  );
}
