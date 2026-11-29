# Dragon Bones: the loss of written heritage

ARTD6232 Creative Technologies 1, final project (projects 2 and 3 combined). Yi Han, 2026.

Oracle bones carry the earliest Chinese writing. They were once sold as "dragon bones", ground into powder and taken as medicine. The objects were used, but the writing on them was lost.

A wall of carved bricks stands behind a table with three bone pieces. Each knock on the table cracks a bone. The third knock shatters it, and one brick of the wall breaks, in random order. Bricks that lose their support wobble and drop. After 25 bricks the rest of the wall collapses at once, with dust. The wall does not come back.

On the table there is also a stone mortar with a pestle, and a blue-and-white bowl. The broken pieces are ground into powder in the mortar, in eight strokes, and a second camera looks into the mortar.

**Status: work in progress.** This repository is updated step by step as the project is built.

## Run

- TouchDesigner 2025 (Windows). Open `dragon_bones.toe`.
- Input: the laptop microphone. Knock on the table.
- Keys (click the TouchDesigner window first): `G` grinds one stroke, `V` switches between the main view and the mortar camera, `R` puts everything back to the start.
- The project still loads its models, textures and motion data from fixed folders on my computer. Moving them into this repository with relative paths is the next step, so at the moment the file opens but the wall will be empty on another computer.

## Files

- `dragon_bones.toe` - the TouchDesigner project.
- `src/` - the Python callbacks and the GLSL shader code inside the project, copied out as text so they can be read without TouchDesigner.
  - `wall_callbacks.py` - which brick breaks, how the fragments fly, which bricks drop, when the wall collapses.
  - `collapse_pose_callbacks.py`, `collapse_vertex.glsl`, `collapse_pixel.glsl` - the collapse has 3941 fragments. Their positions are sent to the graphics card and each fragment is moved there, so the project keeps running at about 40 to 50 frames per second.
  - `dust_callbacks.py` - the dust.
  - `knock_callbacks.py` - listens for the knock.
  - `driver_knock_grind_camera.py` - runs every frame: counts the knocks, moves the grinding forward, switches the camera, and resets on `R`.
  - `bone_pose_callbacks.py` - how the bone pieces break into fragments.
  - `grind_pose_callbacks.py`, `grind_dust_callbacks.py` - the pieces in the mortar turning into powder, and the fine dust.
- `assets/` - the models and textures for the bone pieces, mortar, pestle and bowl.
- `docs/` - screenshots.

## Next

- Assets with relative paths. A video of the project running.
- Grinding by sound, and a drinking step with a sensor.
- Knock input from the XIAO nRF52840 Sense board instead of the laptop microphone.
- The object to project onto.

## My work and AI use

A full statement will be added here before submission. In short, at this stage:

- Mine: the topic and the argument; the rules (three knocks, random order, the wall does not come back); the bone pieces, the table and the first five carved bricks, modelled by hand in Maya; the operator network in TouchDesigner, which I placed and connected myself; the values.
- Written with an AI coding assistant (Claude): the Python callbacks in `src/` (motion of the fragments, dropping bricks, the collapse, dust), the GLSL shader code and the graphics-card setup for the collapse, and the Blender script that cuts the bricks into fragments and carves the other bricks after my five.
