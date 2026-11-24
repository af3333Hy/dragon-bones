# Dragon Bones: the loss of written heritage

ARTD6232 Creative Technologies 1, final project (projects 2 and 3 combined). Yi Han, 2026.

Oracle bones carry the earliest Chinese writing. They were once sold as "dragon bones", ground into powder and taken as medicine. The objects were used, but the writing on them was lost.

A wall of carved bricks stands behind a table with three bone pieces. Each knock on the table cracks a bone. The third knock shatters it, and one brick of the wall breaks, in random order. Bricks that lose their support wobble and drop. The wall does not come back.

**Status: work in progress.** This repository is updated step by step as the project is built.

## Run

- TouchDesigner 2025 (Windows). Open `dragon_bones.toe`.
- Input: the laptop microphone. Knock on the table.
- The project still loads its models, textures and motion data from fixed folders on my computer. Moving them into this repository with relative paths is the next step, so at the moment the file opens but the wall will be empty on another computer.

## Files

- `dragon_bones.toe` - the TouchDesigner project.
- `src/` - the Python callbacks inside the project, copied out as text so they can be read without TouchDesigner.
- `docs/` - screenshots.

## Next

- Assets with relative paths. A video of the project running.
- After about 25 bricks the rest of the wall collapses at once.
- Knock input from the XIAO nRF52840 Sense board instead of the laptop microphone.
- The object to project onto.

## My work and AI use

A full statement will be added here before submission. In short, at this stage:

- Mine: the topic and the argument; the rules (three knocks, random order, the wall does not come back); the bone pieces, the table and the first five carved bricks, modelled by hand in Maya; the operator network in TouchDesigner, which I placed and connected myself; the values.
- Written with an AI coding assistant (Claude): the Python callbacks in `src/` (motion of the fragments, dropping bricks, dust) and the Blender script that cuts the bricks into fragments and carves the other bricks after my five.
