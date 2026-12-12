import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { ArrowLeft, Heart, Play, Shield, Sparkles, Swords, Wind, Zap } from 'lucide-react';
import * as THREE from 'three';
import { HEROES, type Hero } from '../game/heroes';
import { createContactShadowTexture, createPlayerModel3D, disposeObject3D } from '../game/models3d';
import './CharacterSelection.css';

const heroIcons = { exile: Wind, vanguard: Shield, arcanist: Sparkles };

function HeroPreview({ hero }: { hero: Hero }) {
  const mount = useRef<HTMLDivElement>(null);
  const model = useRef<ReturnType<typeof createPlayerModel3D> | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const Icon = heroIcons[hero.id];

  useEffect(() => {
    const host = mount.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    } catch {
      setUnavailable(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.setClearColor(0x000000, 0);
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
    camera.position.set(4.4, 2.8, 4.1);
    camera.lookAt(0, 1.13, 0);
    const key = new THREE.DirectionalLight(0xffe6bd, 3);
    key.position.set(4, 6, 3);
    const rim = new THREE.DirectionalLight(0xc0a0ff, 3);
    rim.position.set(-4, 3, -3);
    scene.add(key, rim, new THREE.HemisphereLight(0xe7dcff, 0x35213e, 2));

    const player = createPlayerModel3D(createContactShadowTexture());
    model.current = player;
    scene.add(player.root);
    const pedestal = new THREE.Mesh(
      new THREE.CylinderGeometry(1.05, 1.22, 0.22, 8),
      new THREE.MeshStandardMaterial({ color: 0x4c1d95, roughness: 0.72, metalness: 0.28 }),
    );
    pedestal.position.y = -0.115;
    scene.add(pedestal);

    const resize = new ResizeObserver(() => {
      const { clientWidth: width, clientHeight: height } = host;
      if (!width || !height) return;
      renderer.setSize(width, height);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    });
    resize.observe(host);
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    renderer.setAnimationLoop((ms) => {
      const sway = reducedMotion.matches ? 0 : Math.sin(ms / 1700) * 0.38;
      player.root.rotation.y = -0.42 + sway;
      renderer.render(scene, camera);
    });

    return () => {
      renderer.setAnimationLoop(null);
      resize.disconnect();
      model.current = null;
      disposeObject3D(scene);
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  useEffect(() => model.current?.setHeroAppearance(hero), [hero]);

  return (
    <div className="hero-preview" role="img" aria-label={`${hero.name} character preview`}>
      <div className="hero-preview-ring" aria-hidden="true" />
      <div className="hero-preview-model" ref={mount} aria-hidden="true" />
      {unavailable && <Icon className="hero-preview-fallback" size={108} aria-hidden="true" />}
    </div>
  );
}

interface CharacterSelectionProps {
  initialHero: Hero;
  onConfirm: (hero: Hero) => void;
  onBack: () => void;
}

export function CharacterSelection({ initialHero, onConfirm, onBack }: CharacterSelectionProps) {
  const [selected, setSelected] = useState(initialHero);

  return (
    <main className="hero-selection fixed inset-0 z-20 overflow-auto px-4 py-6 sm:px-6 sm:py-8" aria-labelledby="hero-title">
      <div className="mx-auto flex min-h-full w-full max-w-4xl flex-col justify-center gap-4 sm:gap-5" style={{ '--hero-accent': selected.color } as CSSProperties}>
        <header className="text-center">
          <h1 id="hero-title" className="fnf-outline-text font-cartoon text-4xl leading-tight font-bold tracking-wide sm:text-6xl">
            CHOOSE YOUR HERO
          </h1>
        </header>

        <div className="fnf-box flex flex-col gap-4 bg-[#4c1d95]/95 p-3 sm:p-5">
          <div className="hero-roster" role="group" aria-label="Playable characters">
            {HEROES.map((hero) => {
              const Icon = heroIcons[hero.id];
              return (
                <button
                  key={hero.id}
                  type="button"
                  className="fnf-btn hero-card"
                  style={{ '--card-accent': hero.color } as CSSProperties}
                  aria-pressed={selected.id === hero.id}
                  autoFocus={initialHero.id === hero.id}
                  onClick={() => setSelected(hero)}
                >
                  <Icon size={24} aria-hidden="true" />
                  <span><strong>{hero.name}</strong><small>{hero.role}</small></span>
                </button>
              );
            })}
          </div>

          <section className="hero-sheet" aria-labelledby="selected-hero">
            <HeroPreview hero={selected} />
            <div className="hero-details" aria-live="polite">
              <p className="text-xs font-extrabold uppercase tracking-wider text-[#facc15]">{selected.role}</p>
              <h2 id="selected-hero" className="fnf-outline-sm font-cartoon text-3xl leading-tight font-bold sm:text-4xl">{selected.name}</h2>
              <p className="mt-1 text-sm font-bold text-[#f4eaff]">{selected.description}</p>
              <dl className="hero-stats">
                <div><dt><Heart size={15} /> Health</dt><dd>{selected.health}</dd></div>
                <div><dt><Swords size={15} /> Damage</dt><dd>{selected.damage}</dd></div>
                <div><dt><Wind size={15} /> Speed</dt><dd>{selected.speed}</dd></div>
              </dl>
              <dl className="hero-abilities">
                <div>
                  <dt>{selected.passive} <span>Passive</span></dt>
                  <dd>{selected.passiveText}</dd>
                </div>
                <div>
                  <dt><Zap size={15} /> {selected.ability} <span>Active [Q] / {selected.cooldown}s cooldown</span></dt>
                  <dd>{selected.abilityText}</dd>
                </div>
              </dl>
            </div>
          </section>

          <footer className="hero-selection-actions">
            <button type="button" className="fnf-btn menu-action menu-action-secondary" onClick={onBack}>
              <ArrowLeft className="size-5 shrink-0" aria-hidden="true" /> BACK
            </button>
            <button type="button" className="fnf-btn menu-action menu-action-primary hero-confirm" onClick={() => onConfirm(selected)}>
              <Play className="size-6 shrink-0 fill-[#090514]" aria-hidden="true" /> BEGIN ADVENTURE
            </button>
          </footer>
        </div>
      </div>
    </main>
  );
}
