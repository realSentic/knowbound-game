export type MusicTheme = 'title' | 'dungeon' | 'boss';

export type SfxKind =
  | 'slash'
  | 'hit'
  | 'telegraph'
  | 'lunge'
  | 'slam'
  | 'hurt'
  | 'dash'
  | 'pickup'
  | 'correct'
  | 'wrong'
  | 'chest'
  | 'rune'
  | 'cast'
  | 'bow'
  | 'victory';

const BASS_NOTES_DUNGEON = [73.42, 73.42, 87.31, 98.0, 110.0, 98.0, 87.31, 65.41];
const LEAD_NOTES_DUNGEON = [293.66, 349.23, 392.0, 440.0, 523.25, 440.0, 392.0, 349.23];
const LEAD_NOTES_BOSS = [293.66, 329.63, 349.23, 440.0, 587.33, 523.25, 440.0, 392.0];
const LEAD_NOTES_TITLE = [261.63, 329.63, 392.0, 523.25, 392.0, 440.0, 349.23, 392.0];

class KnowBoundSoundEngine {
  private ctx: AudioContext | null = null;
  private muted = false;
  private musicVolume = 0.35;
  private sfxVolume = 0.55;
  private theme: MusicTheme = 'title';
  private stepIdx = 0;
  private timerId: number | null = null;
  private customAudioEl: HTMLAudioElement | null = null;
  private customTrackName: string | null = null;

  private ensureContext(): AudioContext | null {
    if (typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  public unlock(): void {
    this.ensureContext();
    this.startMusicLoop();
  }

  public isMuted(): boolean {
    return this.muted;
  }

  public toggleMute(): boolean {
    this.muted = !this.muted;
    if (this.customAudioEl) {
      this.customAudioEl.muted = this.muted;
    }
    return this.muted;
  }

  public getMusicVolume(): number {
    return this.musicVolume;
  }

  public setMusicVolume(v: number): void {
    this.musicVolume = Math.max(0, Math.min(1, v));
    if (this.customAudioEl) {
      this.customAudioEl.volume = this.musicVolume;
    }
  }

  public getSfxVolume(): number {
    return this.sfxVolume;
  }

  public setSfxVolume(v: number): void {
    this.sfxVolume = Math.max(0, Math.min(1, v));
  }

  public getCustomTrackName(): string | null {
    return this.customTrackName;
  }

  public loadCustomPixabayFile(file: File): void {
    if (this.customAudioEl) {
      this.customAudioEl.pause();
      URL.revokeObjectURL(this.customAudioEl.src);
    }
    const url = URL.createObjectURL(file);
    const audio = new Audio(url);
    audio.loop = true;
    audio.volume = this.musicVolume;
    audio.muted = this.muted;
    this.customAudioEl = audio;
    this.customTrackName = file.name;
    void audio.play().catch(() => {
      // Will start on next user gesture
    });
  }

  public clearCustomTrack(): void {
    if (this.customAudioEl) {
      this.customAudioEl.pause();
      URL.revokeObjectURL(this.customAudioEl.src);
      this.customAudioEl = null;
    }
    this.customTrackName = null;
  }

  public setTheme(theme: MusicTheme): void {
    if (this.theme === theme) return;
    this.theme = theme;
    this.stepIdx = 0;
  }

  public startMusicLoop(): void {
    if (typeof window === 'undefined' || this.timerId !== null) return;
    // 128 BPM 8th-note step (~234ms)
    this.timerId = window.setInterval(() => {
      this.tickBeat();
    }, 234);
  }

  public stopMusicLoop(): void {
    if (this.timerId !== null && typeof window !== 'undefined') {
      window.clearInterval(this.timerId);
      this.timerId = null;
    }
  }

  private tickBeat(): void {
    if (this.muted || this.musicVolume <= 0.01) return;
    if (this.customAudioEl) {
      if (this.customAudioEl.paused) {
        void this.customAudioEl.play().catch(() => {});
      }
      return;
    }
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;

    const now = ctx.currentTime;
    const step = this.stepIdx % 8;
    this.stepIdx++;

    const vol = this.musicVolume * 0.25;

    // Kick on 0, 4 (and 6 for boss)
    if (step === 0 || step === 4 || (this.theme === 'boss' && step === 6)) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(140, now);
      osc.frequency.exponentialRampToValueAtTime(42, now + 0.11);
      gain.gain.setValueAtTime(vol * 1.4, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.13);
    }

    // Snare/Clap on 2 and 6
    if (step === 2 || step === 6) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(240, now);
      osc.frequency.exponentialRampToValueAtTime(90, now + 0.07);
      gain.gain.setValueAtTime(vol * 0.75, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.08);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.09);
    }

    // Funky Bassline
    const bassFreq = BASS_NOTES_DUNGEON[step];
    const bassOsc = ctx.createOscillator();
    const bassGain = ctx.createGain();
    bassOsc.type = 'sawtooth';
    bassOsc.frequency.setValueAtTime(bassFreq, now);
    bassGain.gain.setValueAtTime(vol * 0.55, now);
    bassGain.gain.exponentialRampToValueAtTime(0.001, now + 0.19);
    bassOsc.connect(bassGain).connect(ctx.destination);
    bassOsc.start(now);
    bassOsc.stop(now + 0.2);

    // Lead Synth
    if (this.theme !== 'title' || step % 2 === 0) {
      const leadTable =
        this.theme === 'boss'
          ? LEAD_NOTES_BOSS
          : this.theme === 'title'
          ? LEAD_NOTES_TITLE
          : LEAD_NOTES_DUNGEON;
      const freq = leadTable[(step + (this.stepIdx > 16 ? 2 : 0)) % leadTable.length];
      const leadOsc = ctx.createOscillator();
      const leadGain = ctx.createGain();
      leadOsc.type = this.theme === 'boss' ? 'square' : 'triangle';
      leadOsc.frequency.setValueAtTime(freq, now);
      leadGain.gain.setValueAtTime(vol * 0.45, now);
      leadGain.gain.exponentialRampToValueAtTime(0.001, now + 0.17);
      leadOsc.connect(leadGain).connect(ctx.destination);
      leadOsc.start(now);
      leadOsc.stop(now + 0.18);
    }
  }

  public playSfx(kind: SfxKind, param = 0): void {
    if (this.muted || this.sfxVolume <= 0.01) return;
    const ctx = this.ensureContext();
    if (!ctx) return;

    const now = ctx.currentTime;
    const v = this.sfxVolume * 0.45;
    const jitter = 0.94 + Math.random() * 0.12;

    const playTone = (
      type: OscillatorType,
      f1: number,
      f2: number,
      dur: number,
      gainScale = 1,
      delay = 0
    ) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(f1 * jitter, now + delay);
      osc.frequency.exponentialRampToValueAtTime(Math.max(25, f2 * jitter), now + delay + dur);
      gain.gain.setValueAtTime(v * gainScale, now + delay);
      gain.gain.exponentialRampToValueAtTime(0.001, now + delay + dur);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now + delay);
      osc.stop(now + delay + dur + 0.01);
    };

    switch (kind) {
      case 'slash':
        playTone('triangle', 520, 140, 0.11, 0.9);
        break;
      case 'hit':
        playTone('sawtooth', 220, 65, 0.12, 1.1);
        playTone('square', 440, 180, 0.07, 0.7);
        break;
      case 'telegraph':
        playTone('square', 320, 740, 0.24, 0.6);
        break;
      case 'lunge':
        playTone('sawtooth', 280, 90, 0.2, 0.95);
        break;
      case 'slam':
        playTone('sine', 150, 38, 0.28, 1.3);
        playTone('sawtooth', 120, 45, 0.22, 0.7);
        break;
      case 'hurt':
        playTone('sawtooth', 190, 72, 0.22, 1.15);
        break;
      case 'dash':
        playTone('sine', 340, 680, 0.11, 0.75);
        break;
      case 'pickup':
        playTone('triangle', 523.25, 523.25, 0.08, 0.8, 0);
        playTone('triangle', 659.25, 659.25, 0.1, 0.9, 0.07);
        playTone('triangle', 783.99, 783.99, 0.14, 1.0, 0.14);
        break;
      case 'correct':
        playTone('triangle', 523.25, 523.25, 0.1, 0.9, 0);
        playTone('triangle', 659.25, 659.25, 0.1, 0.9, 0.09);
        playTone('triangle', 783.99, 1046.5, 0.24, 1.0, 0.18);
        break;
      case 'wrong':
        playTone('sawtooth', 210, 175, 0.16, 0.85, 0);
        playTone('sawtooth', 165, 110, 0.25, 0.9, 0.15);
        break;
      case 'chest':
        playTone('square', 360, 720, 0.15, 0.7);
        break;
      case 'rune': {
        const notes = [440, 554.37, 659.25, 880];
        const f = notes[param % notes.length];
        playTone('triangle', f, f * 1.02, 0.18, 0.95);
        break;
      }
      case 'cast':
        playTone('sine', 425, 875, 0.12, 0.78);
        playTone('triangle', 720, 540, 0.16, 0.38, 0.035);
        break;
      case 'bow':
        playTone('triangle', 480, 210, 0.12, 0.8);
        break;
      case 'victory':
        playTone('triangle', 523.25, 523.25, 0.12, 1.0, 0);
        playTone('triangle', 659.25, 659.25, 0.12, 1.0, 0.11);
        playTone('triangle', 783.99, 783.99, 0.12, 1.0, 0.22);
        playTone('triangle', 1046.5, 1046.5, 0.35, 1.1, 0.33);
        break;
    }
  }
}

export const soundEngine = new KnowBoundSoundEngine();
