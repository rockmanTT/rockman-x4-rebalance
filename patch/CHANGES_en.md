# Rockman X4 Lite 2.0 — v1.01 Changes from the Original

Order: Common → X → Zero. Values are written as original → patched.

## Common

**Damage**
- Bosses: every special-weapon immunity is removed and damage is redefined. Buster lemon 1, semi-charge 2, full charge 3. Special weapons have separate tables for normal, weakness, charged and charged-weakness hits.
- Regular enemies: where they were immune to special weapons they now take at least 1 damage. Shield and guard-state checks are unchanged.
- Double Cyclone (normal and charged) +1 and Rising Fire (normal) +1, against regular enemies and bosses.

**Boss difficulty**
- The fixed attack patterns that followed a weakness hit are removed. Slash Beast, Magma Dragoon, Frost Walrus and Jet Stingray pick their usual patterns, and Split Mushroom uses its original pattern only 50% of the time.
- After a boss's pattern is interrupted by a weakness reaction, it cannot be interrupted again for 5 seconds (damage still applies). During that time the boss body moves 1.33× faster. Projectile speed and hit invincibility length are unchanged.

**Special-weapon ammo (normal shots)**
- Lightning Web 12 → 18, Soul Body 8 → 12, Frost Tower 16 → 21, Rising Fire 16 → 21 (cost cycles 2/2/3). Other weapons are unchanged.

## X

**Arm parts**
- L1+R1: originally returns to the buster; now switches Plasma ↔ Stock. It resets the charge and aura and returns to the buster.
- Stock charge: 2+1+1 (90f/120f/150f) → 2+2. Two shots at 60f, four at 120f, and the full-charge pink glow also appears at 120f.
- The Stock part charges automatically while the buster is selected and fires the moment you press the button.
- Stock shots are kept when you use a special weapon. They are lost only when you switch weapons or arms.
- Plasma residual orb: lifetime 90f → 45f. The re-hit interval is unchanged.

**Movement**
- Hover: moving no longer cuts the remaining hover time to 40 frames. Hover lasts about 3 seconds (180f) regardless of movement.

**Special weapons**
- Lightning Web: two at once. Deployment time 105f → 126f. If it hits an enemy in flight it deploys at that enemy, and it re-hits every 12f.
- Frost Tower: two at once, one shot per second. Startup, formation and recovery are shorter (31f → 19f total) and the fall is about twice as fast. The charged tower's block-wave interval is 40f → 46f.
- Charged Soul Body: instead of a hologram, X stays frozen and invincible in the activation pose while six dash clones charge the nearest enemy at 30f intervals. Weakness reactions apply.
- Rising Fire: recovery 10/10 → 8/8, shot speed ×1.4, hit width ×2. It aims at the nearest enemy within ±30° upward when fired.
- Double Cyclone: it pierces instead of vanishing on hit, and the hitbox is ×1.2. The left and right shots each aim at the nearest enemy on their own side, with a gentler arc that carries them further forward. The charged version survives X being hit and its hitbox height goes 54 → 96.
- Ground Hunter: shot speed 6 → 8, cooldown 20/10 → 18/9, 3 shots → 5. It climbs the wall in front of it. The charged version branches automatically, with double the range, in 8 pairs every 6f.
- Aiming Laser: the aiming line is hidden and it auto-targets enemies in a 160px forward half-circle. Beam duration 60f → 30f, and it hits bosses once per beam. You can switch weapons while locked on before firing.
- Charged Aiming Laser: super armor (damage without flinching), duration 180f → 270f. With no up/down input it auto-rotates toward enemies within 112px in front, and the whole laser has a hitbox.
- Twin Slasher: angle ±22.5° → ±11.25°, damage normal 2 / weakness 3 (originally 1 / 2).

## Zero

**Move changes**
- Ryuenjin: can be cancelled from the start of the rise into Kuuenbu, Hienkyaku, or Hyouretsuzan (if you own Hienkyaku).
- Hyouretsuzan: can be cancelled using remaining air resources (only Kuuenbu after a dash jump), and the dive starts at 5.0 instead of 3.0.
- Shippuuga: usable during an air dash, and can be cancelled into a jump or dash after the hit. Recovery is halved, and when it ends in the air Zero falls at once without the sword-sheathing motion.
- Raijingeki: startup 20f → 13f, thrust reach +16px.
- Tenkuuha: the basic attack hitbox reaches +20px forward and +4px up and down, with a crescent effect. The jump slash is excluded.
- Rakuhouha: leaves an afterimage trail, and enemies that survive the pierce get lingering orbs (up to 6, 1 damage every 5f).

**Damage and weaknesses**
- Shippuuga 3 (weakness 4), Raijingeki / Ryuenjin / Hyouretsuzan 4 (weakness 5), Rakuhouha 3 against every boss (Sigma 4). Boss immunities are removed.
- The weakness cycle is redefined:
  - Slash Beast: weak to Hienkyaku (body collision during an air dash 2, an air slash or Kuuenzan after the dash 5). Raijingeki is normal damage 4.
  - Cyber Peacock: Kuuenzan 4. Ryuenjin is normal damage 4.
  - Magma Dragoon: Tenkuuha ground third hit 4. Raijingeki is normal damage 4.
  - Web Spider: Shippuuga 5. Hitting the web or the body with Shippuuga cuts the web.

**Black Zero (secret command)**
- Damage taken matches Ultimate-Armor X (2/3), and the large knockback becomes a small flinch. Saber swing speed is ×1.33.

## Versions
- The same changes apply to the Korean retail release (SLPS-00902), the North American release (SLUS-00561), and the Japanese release (SLPS-00902).

## v1.01 changes (from v1.0)
- Slash Beast: Hienkyaku air-dash body-collision damage 5 → 2 (the weakness reaction is unchanged).
- Storm Owl: the hurt-pose wait after landing from an Aiming Laser hit goes 30f → 60f.
- Storm Owl: Charged Aiming Laser tick damage 1 → 2.
