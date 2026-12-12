export const HEROES = [
  {
    id: 'exile', name: 'The Exile', role: 'Rogue', health: 90, damage: 20, speed: 300,
    color: '#58dfd1', armor: '#235858', description: 'An agile duelist who slips past attacks and strikes before enemies can recover.',
    passive: 'Fleet Footed', passiveText: 'Moves 22% faster than the standard 245 speed.',
    ability: 'Shadow Dash', abilityText: 'Surge forward, evading damage during the dash.', cooldown: 3,
  },
  {
    id: 'vanguard', name: 'The Vanguard', role: 'Warrior', health: 145, damage: 24, speed: 220,
    color: '#f2ad6f', armor: '#8a342d', description: 'A durable frontline fighter who closes the distance and crushes nearby foes.',
    passive: 'Iron Constitution', passiveText: 'Starts with 145 maximum health.',
    ability: 'Heavy Strike', abilityText: 'Deal double base damage to nearby enemies in every direction.', cooldown: 4,
  },
  {
    id: 'arcanist', name: 'The Arcanist', role: 'Mage', health: 80, damage: 16, speed: 245,
    color: '#c8a4ff', armor: '#65349e', description: 'A spellcaster who fights exclusively at range with long-reaching magic bolts.',
    passive: 'Arcane Aptitude', passiveText: 'Arcane Blast deals 50% bonus ability damage.',
    ability: 'Arcane Blast', abilityText: 'Launch a magical projectile that deals 42 damage on impact.', cooldown: 3.5,
  },
] as const;

export type Hero = (typeof HEROES)[number];

export const ARCANE_BLAST_DAMAGE = 28 * 1.5;
