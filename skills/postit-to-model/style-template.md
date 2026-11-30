# Model style

<!-- Kept at art/style.md in the game's project. Claude (postit-to-model skill) reads it before every model and
keeps to it, so models made weeks apart, in different sessions, look like one family. Change it when the
style changes; Claude updates it when the designer sets a new rule ("orange means armour from now on"). -->

## Camera and size

- **Game camera:** looks down 30° from the front (CamGame). Orthographic.
- **Size in play:** a small enemy is about 50 pt tall on the phone, a boss about 300 pt. The game-size check
  renders at these heights.
- **Scale:** 1 unit = 1 m. The player's ship is 1.2 units long, and the corridor is 15 units wide.

## Shape language

- **Lean:** walls lean 20° (`mk.block(..., lean=20)`). The logo and the interface use the same angle.
- **Read at size:** use few thick parts and stepped bodies. Avoid thin blades, posts and tip balls. Glowing studs
  stand in for small detail.
- **Poly budget:** a small enemy has 300–500 triangles, a boss up to 5000.
- **Bevel:** 0.025 units on corners sharper than 30°.

## Colour means one thing

| Role | Material name | Linear RGB | For |
|---|---|---|---|
| Enemy body | Body | 0.50, 0.03, 0.06 | Hulls, shells |
| Armour | Armor | 0.95, 0.38, 0.05 | Plates that take hits |
| Dark | Dark | 0.05, 0.06, 0.08 | Weapons, joints, vents |
| Light | CoreGlow | 1.00, 0.30, 0.38 | Eyes, cores, weak spots (emissive) |
| Reserved | — | white | Bonuses only: never on an enemy |

## Effects

- The game draws lasers, flames, muzzle flashes and sparks. The model carries `Muzzle…` markers where they leave.
- Previews show the effects from an `FX` collection, rendered with glow.

## Export

- **Format:** glb with animation as one clip.
- **Folder:** `Assets/Models/`.
- **Name:** the scene's name, in PascalCase.
