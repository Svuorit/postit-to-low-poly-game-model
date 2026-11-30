# The exported model format

`scripts/export.sh FILE.blend --format swift --out DIR` writes one Swift file per model. The file holds plain arrays,
so any Metal (or other) renderer can use it without a loader. Each file declares
`enum <Name>Model { static let model: ExportedModel }`. The types are in `ExportedModel.swift`, which the exporter
copies next to the models. `AllModels.swift` lists every model in the folder.

## Axes and units

Blender is Z up, and the model's front faces −Y. The app is y up, and the front faces −z.

    app (x, y, z) = Blender (−X, Z, Y)

This is a proper rotation, so faces keep their winding. One Blender unit is one app unit.

## Model

| Field | Meaning |
|---|---|
| `name` | The model's name. |
| `boundsMin`, `boundsMax` | Axis-aligned bounds of all pieces at rest. |
| `groundY` | Where the ground is, if the .blend has a helper named `_Ground`, `_Deck` or `_Floor` (its top face). The viewer lays its deck there and hides what lies below it. |
| `animationFPS` | The sampling rate of the pieces' tracks, or nil if nothing moves. |
| `pieces` | One per visible mesh object. |
| `clips` | Named stretches of the tracks from the .blend's timeline markers, as `start` and `end` in seconds ("open" 0–1 s, "twinkle" 1–3 s). Empty when there are no markers: the whole track is one animation. |
| `markers` | Empties named `Muzzle…` or `Socket…`: where a shot, beam or flame leaves the model, or where something attaches. Each has a `position`, a `direction` (the empty's local +Y) and the `piece` it rides on (apply that piece's matrix first, so the marker follows the animation). |

## Piece

| Field | Meaning |
|---|---|
| `name` | The Blender object's name. |
| `pivot` | The object's origin in model space. Turn or move the piece about it. |
| `spin` | Optional (axis x, y, z, degrees per second). Set in Blender with `modelkit.spin(ob, axis, speed)`. |
| `track` | Optional animation: per frame, a 3 × 4 matrix (12 floats, column by column) from the rest pose to that frame. |
| `parts` | One per material the piece uses. |

Pieces are exported in model space at rest, where the file was saved. Drawing every piece with the identity
matrix shows the whole model as built.

## Part

| Field | Meaning |
|---|---|
| `material` | The Blender material's name. |
| `color` | The material's viewport colour (`diffuse_color`), linear RGB. |
| `glow` | True if the material is light: its name contains "Glow", or it has the custom property `glow = 1`. |
| `triangles` | 13 floats per triangle (below). |

## Triangle: 13 floats

    ax ay az   bx by bz   cx cy cz   mask   aoA aoB aoC

- **mask** says which edges get an outline line: 1 = edge b–c, 2 = edge c–a, 4 = edge a–b. An edge is outlined if
  it is open, if its faces bend more than 28°, or if it is marked Sharp. Seam turns it off. Edges made by
  triangulating a polygon never are. `--no-glow` writes 0 everywhere. The outline is a style (the viewer's Neon
  look), not something a renderer needs.
- **ao** is ambient occlusion baked at each corner: 1 = open, 0 = fully hidden. Each corner casts 160 rays over
  its hemisphere against the whole model. `--ao-distance` sets how far an occluder can be (in model units).
  Light parts neither cast nor receive it.

## Drawing it (what the viewer does)

- **Flat faces.** Each triangle gets one normal, `normalize(cross(b − a, c − a))`.
- **Outlines with no extra geometry.** Each corner gets a barycentric coordinate: (1, 0, 0), (0, 1, 0), (0, 0, 1).
  For an edge that should not glow, add a large constant (10) to the component of the corner opposite it, on all
  three corners. In the fragment shader, `min(bary / fwidth(bary))` is the distance in pixels to the nearest glowing
  edge. Draw a line where it is under the line width.
- **Occlusion.** Multiply the surface's light by `0.25 + 0.75 * ao`, so even a deep crease keeps a quarter of
  its light.
- **Animation.** A piece's matrix at time t is the track's frame at `t × animationFPS`, interpolated between two
  frames. Apply it before the spin.

See `viewer/Viewer/Renderer.swift` and `Shaders.metal` in the repository. Together they are about 400 lines.
