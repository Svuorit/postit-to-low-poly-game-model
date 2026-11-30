# What to say to Claude

These are prompts for each step of the loop, close to what was actually said while making the game. Claude follows
the skill (`SKILL.md`) for the how. Your part is to say what the thing is, how big it is, and what's wrong with it.
Write in whatever language you think in (the originals were in Finnish).

## Before you send: drawing and photographing

Any drawing works, but these make the first version closer:

- **Photograph straight down**, with the whole paper in the frame and even light without your hand's shadow. A
  photo at an angle makes the near end of the drawing look bigger. Claude can straighten it, but a flat photo is
  better.
- **Choose the view that matters.**
  - A creature that crawls on the floor reads best from the top, with a side view for height.
  - A boss that faces the player reads best from the front.
  - A three-quarter view is fine for the feel, but then Claude estimates the proportions.
- **Draw the parts that carry the character as big as you mean them.** Claude keeps big claws big. If a size could
  be perspective, say which you meant.
- **Say in words what the drawing can't show:** what moves, what shoots, what glows, how big it is in the game.
- **Draw effects (lasers, flames, muzzle flashes) if you like.** Claude reads them as the attack, models where they
  come from, and shows them in previews. The game draws them.

## 0. Check the setup

> Run the postit-to-model selftest.

> Export the example turret as glb and open it in Quick Look. (Or, in this repository: export it as Swift into
> the viewer, build the viewer for the simulator and show me a screenshot.)

To practise before using your own drawings, try the turret's original post-it: see
[example/turret](../example/turret/README.md#try-the-loop-on-it).

## Set the style once

> Set up the style for this game. The camera looks down at about 30°, enemies are about 50 pt tall on the phone,
> and walls lean 20°. Red is enemies, orange is armour, and white is only for bonuses. Export glb into
> Assets/Models.

> From now on bosses can be twice that size. Put it in the style.

## 1. Send a sketch

Say three things with the photo: what it is, how big it is next to something known, and anything the drawing
can't show (how it moves, what glows).

> Here's a post-it sketch of a turret for my game: side view on the left, front view on the right. It stands on
> the floor and should fit inside a box of 1.7 × 1.6 × 1.7 units. The note says it rises out of a hatch in the
> floor. Read it off a grid first and tell me how you read each line before you build anything.

> This is a boss, drawn as a front view seen a little from above. The paper ran out at the bottom. Its ring of
> plates should match the radius of the other boss (2.85 units). The swooshes behind the pods are flames.

## 2. Build it

> That reading is right, except the inner line is a recessed panel, not a window. Build it in my open Blender as
> turret/build_turret.py, using modelkit. Show me the sketch beside the front, side and game-camera renders.

## 3. Give feedback

Keep it short and visual, one or two changes a round.

> Too fussy. Fewer, thicker parts. Make the barrel twice as thick.

> The claws should be chunkier and the dome darker. Everything else is good.

> Closer. The top should curve like in the sketch, it's flat now.

> The pincers are too small. Make them as big as in the sketch, bigger than you think is realistic.

## 4. Choose between options

> Give me three colour options for the flames side by side: ember, crimson and orange.

## 5. Check it at game size

> Show it at game size next to the turret. What disappears at that size?

> It reads as noise in the game. Make it read at 50 pt: a stepped body, dark discs instead of blades, glowing studs
> instead of thin emitters.

## 6. Make it move

> Make it rise out of the hatch over two seconds: the doors slide apart, the lift brings it up, then the barrel
> slides out.

> Make the rotor discs turn about their own centres, the left and right ones in opposite directions.

## 7. Export it and look at it where it will be used

> Export it as glb into Assets/Models, with its animation.

> Export it as usdz so I can open it on my phone from Files.

> Export it as Swift into the viewer, run it on the simulator and send me Close-up and Game size screenshots.

## 8. When it isn't working

> Three rounds have missed. I'll draw the part that's wrong. Wait for the sketch.

> Here's a reference image of the feeling I'm after. Don't copy it: tell me which two or three things in it
> matter and use only those.

## Sounds

> Write a sound for the turret firing: a heavy cannon shot with a short metallic clank, about 0.4 seconds. Render
> it and tell me how loud it is next to the others as a phone plays it.

> It's too thin. More weight, less ring.

## Test builds

> Bundle what we've done into one TestFlight build. Write the tester notes: what's new, and one thing to try.
