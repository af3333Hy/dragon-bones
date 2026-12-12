# Dragon Bones: the loss of written heritage

ARTD6232 Creative Technologies 1, final project (projects 2 and 3 combined). Yi Han, 2026.

Oracle bones carry the earliest Chinese writing. They were once sold as "dragon bones", ground into powder and taken as medicine. The objects were used, but the writing on them was lost.

A wall of carved bricks stands behind a table with three bone pieces. Each knock on the table cracks a bone. The third knock shatters it, and one brick of the wall breaks, in random order. Bricks that lose their support wobble and drop. After 25 bricks the rest of the wall collapses at once, with dust. The wall does not come back.

On the table there is also a stone mortar with a pestle, and a blue-and-white bowl. The broken pieces are ground into powder in the mortar, in eight strokes, and a second camera looks into the mortar.

## Pictures

The wall, the table and the bones in TouchDesigner:

![Wall, table and bones](docs/2026-11-18_wall_table_bones.jpg)

The wall of 104 bricks, laid on the grid of the boxes:

![104 bricks](docs/2026-12-04_box_wall_104_bricks.jpg)

Break, fall, collapse:

![Break, fall, collapse](docs/2026-12-04_box_wall_break_fall_collapse_reset.jpg)

The mortar and the bowl:

![Mortar and bowl](docs/2026-11-29_ground_mortar_bowl_new_bones.jpg)

The real wall of boxes, built and glued by hand:

![Real wall](docs/2026-12-04_real_wall_four_layers_done.jpg)

The printed mortar and pestle, and the board on its battery:

![Printed mortar and pestle](docs/2026-12-04_printed_mortar_pestle_board_on_battery.jpg)

The show on 10 December 2026. The wall projected onto the boxes, whole and after the collapse:

![Projected wall, whole](docs/2026-12-10_show_projection_wall_whole.jpg)

![Projected wall, fallen](docs/2026-12-10_show_projection_wall_fallen.jpg)

Knocking, grinding and lifting the bowl:

![Knock](docs/2026-12-10_show_knock.jpg)

![Grinding](docs/2026-12-10_show_grinding.jpg)

![Bowl](docs/2026-12-10_show_bowl.jpg)

The network of nodes in the final project:

![Network](docs/2026-12-10_touchdesigner_network_final.jpg)

## Video, pictorial and blogs

- Video (58 s): [docs/dragon_bones_video_58s.mp4](docs/dragon_bones_video_58s.mp4). My own actions at the show are cut together with the picture recorded from the final project. Also on the website: https://af3333hy.github.io/creattech_websites/ (Creative Tech 1, Projects tab).
- Mini pictorial (two A3 spreads, PDF): [docs/Dragon_Bones_mini_pictorial.pdf](docs/Dragon_Bones_mini_pictorial.pdf)
- Blogs: [week 9, projection mapping](docs/blog_week09_projection_mapping.pdf) and [weeks 11 and 12, the boards, the wall and the show](docs/blog_week11-12_boards_wall_show.pdf).

## In 100 words

Dragon Bones is a real-time work made in TouchDesigner and projected onto a wall of white boxes. A visitor knocks on a bone with a pestle. A motion sensor on a small board feels the knock and sends it to the computer by Bluetooth. After three knocks a bone breaks, and one brick on the wall of oracle-bone characters breaks as well. When enough bricks are gone, the whole wall falls. Then the visitor grinds the pieces into powder and lifts the bowl to drink. I used Maya, Blender, TouchDesigner, two XIAO nRF52840 Sense boards and a projector. Next semester I will add new technologies to the work and improve each step of the process.

**Status: shown on 10 December 2026.** This is the version from the show.

## Run

- TouchDesigner 2025 (Windows). Open `dragon_bones.toe`.
- Input: two XIAO nRF52840 Sense boards, both over Bluetooth. Knock and grinding: upload `firmware/xiao_knock_mic_ble` to the first board and run `python tools/bridge_class.py`. Drinking: upload `firmware/xiao_bowl_tilt_ble` to the second board (the one on the bowl, with the battery; switch it on) and run `python tools/bridge_bowl_ble.py`. Each bridge passes the board's messages to TouchDesigner as OSC on port 9000.
- The laptop microphone can still be used instead: set `KNOCK_SOURCE` at the top of `src/knock_callbacks.py` to `'mic'`, `'board'` or `'both'`.
- Keys (click the TouchDesigner window first): `G` grinds one stroke, `V` switches between the main view and the mortar camera, `R` puts everything back to the start.
- The project still loads its models, textures and motion data from fixed folders on my computer. Moving them into this repository with relative paths is the next step, so at the moment the file opens but the wall will be empty on another computer.

## Files

- `dragon_bones.toe` - the TouchDesigner project, as it was at the show on 10 December. The drinking step (the bowl lifts and tips towards the screen, nine gulps) is in the `he_drv` text operator inside this file; it is not copied out into `src/`.
- `src/` - the Python callbacks and the GLSL shader code inside the project, copied out as text so they can be read without TouchDesigner.
  - `wall_callbacks.py` - which brick breaks, how the fragments fly, which bricks drop, when the wall collapses.
  - `collapse_pose_callbacks.py`, `collapse_vertex.glsl`, `collapse_pixel.glsl` - the collapse has 3941 fragments. Their positions are sent to the graphics card and each fragment is moved there, so the project keeps running at about 40 to 50 frames per second.
  - `dust_callbacks.py` - the dust.
  - `knock_callbacks.py` - listens for the knock (microphone or board) and counts it.
  - `osc_knock_callbacks.py` - receives the `/knock` message from the board.
  - `driver_knock_grind_camera.py` - runs every frame: counts the knocks, moves the grinding forward, switches the camera, and resets on `R`.
  - `bone_pose_callbacks.py` - how the bone pieces break into fragments.
  - `grind_pose_callbacks.py`, `grind_dust_callbacks.py` - the pieces in the mortar turning into powder, and the fine dust.
- `firmware/xiao_knock_mic_ble/` - the program on the first XIAO board (PlatformIO). I typed it in class, starting from the class example: it sends `/knock` when the accelerometer value jumps, and `/mic` (how loud the microphone hears) five times a second.
- `tools/bridge_class.py` - the bridge from class, runs on the computer: Bluetooth from the first board in, OSC to TouchDesigner out.
- `firmware/xiao_bowl_tilt_ble/` - the program on the second XIAO board, the one that goes on the bowl. I typed it myself, starting from the class example. It works out how far the board is tipped away from flat and sends `/bowl,angle` about ten times a second over Bluetooth, and `/drink,1` once when the angle passes 45 degrees (it is ready again when the angle is back under 20).
- `tools/bridge_bowl_ble.py` - the class bridge with the name of the bowl board: Bluetooth in, OSC to TouchDesigner on port 9000.
- `ai_drafts_unused/` - earlier board programs and bridges written by Claude (`knock_v2`, `bridge_v2.py`, `bowl_v1`, `bridge_bowl.py`). They were used for the first tests on 1 and 2 December and are not used any more; they are kept here for the record.
- `assets/` - the models and textures for the bone pieces, mortar, pestle and bowl.
- `sound/SOURCES.md` - where the five sounds come from and how they were cut.
- `docs/` - screenshots, photos of the show, the video, the mini pictorial and the blogs (PDF).

## Next

- Next semester: new technologies added to the work, and each step of the process improved.
- Assets with relative paths, so that the project opens on another computer.
- What the work needs to run in a public place without me.

## Log

- 1 December: first test with the real board (`docs/2026-12-01_xiao_board.jpg`). The knock now comes from the XIAO board over Bluetooth (21 of 21 knocks arrived). Found that two places in the project were listening to the microphone, so blowing or talking also broke the bones, and one knock counted twice; fixed. After the three bones are broken, the next knock only puts them back.
- 2 December: fixed the picture sometimes going empty after the camera switched back from the mortar. The cross-fade value never stopped shrinking and became too small for the Cross TOP to read; it now stops when it reaches the target. Decided to drop the drinking step and to project on a flat wall of white boxes.
- 2 December (later): Alice lent me a second XIAO board. It goes on the bowl and is read over USB. The computer now receives the tilt angle and a "drink" message when the bowl is tipped; TouchDesigner does not use it yet.
- 4 December: the wall is not flat any more. The real wall will be 6 by 4 white cardboard boxes (15 cm cubes, 90 by 60 cm), and some boxes are pushed forward by one or two box depths, like steps, so the surface goes in and out (`docs/2026-12-04_box_placement_plan.png`, `docs/2026-12-04_box_steps_side_view.png`). The bricks were laid again so that no brick crosses the edge of a box: every box face is 3 by 3 cells, small bricks are one cell, medium ones are four cells inside one box, large ones are a whole box. This gives 104 bricks, each with a different character. The fragments and the collapse were worked out again for the new wall (`tools/wall_6x4_boxes/`, `docs/2026-12-04_box_wall_104_bricks.jpg`, `docs/2026-12-04_box_wall_break_fall_collapse_reset.jpg`). Not done yet: testing with the real board on the new wall, and lining the picture up with the real boxes under the projector.
- 4 December (later): two faults fixed on the new wall. One brick in the bottom row disappeared without fragments, because rubble already lay where its fragments should start and the script skipped them; they are now lifted to the top of the pile. The start of the collapse stuttered, because the collapse models and materials were loaded at that moment; they are now loaded in the first seconds after the file opens. The main camera moved back a little so the mortar and bowl are not cut off (`docs/2026-12-04_box_wall_after_fixes.jpg`).
- 4 December (at school): I built the real wall by hand. Each box is one flat piece of card that folds into a 15 cm cube (`docs/2026-12-04_real_box_flat_blank.jpg`). I glued the boxes row by row; glue dots were too weak, so I used a hot glue gun (`docs/2026-12-04_real_wall_first_layer_glued.jpg`, `docs/2026-12-04_real_wall_hot_glue_gun.jpg`, `docs/2026-12-04_real_wall_third_layer.jpg`, `docs/2026-12-04_real_wall_four_layers_done.jpg`). The mortar and the pestle were 3D printed from my models, and the board now runs on a small battery without a cable (`docs/2026-12-04_printed_mortar_pestle_board_on_battery.jpg`). The test bowl was too small to hold the board, so a bowl 21 cm wide is being printed. A projector is booked for 7 December.
- 7 December: sound added. A bone cracks on the first two knocks and breaks on the third; a brick breaks and falls just after; a short rumble comes on the last knock before the collapse; then the whole wall falls. I listened to several versions and rejected the computer-made ones and a recording of crockery, because they sounded false or like glass. The brick and the wall now use the same recording at two sizes. The five sounds are cut from BBC Sound Effects recordings (`sound/SOURCES.md`). Five Audio File In operators go through a Math operator into one Audio Device Out; the knock code starts each sound (`src/knock_callbacks.py`). Not tested yet with the real board and a real speaker: the volume, the timing, and whether the speaker disturbs the microphone that listens for grinding.
- 7 December (at school): first test with the projector. I set up the box wall and an Epson projector in the classroom. The picture did not fit: the wall goes in and out, so one flat picture cannot line up with every box, and the light did not cover the whole wall until the wall stood further from the projector. The projector has to sit lower than the bottom of the wall. The fix is to place the picture box by box. A numbered grid is projected on the boxes and photographed (`docs/2026-12-07_projector_numbered_grid_on_boxes.jpg`); from the photo, the four corners of each box face are read in grid units; a shader then puts one part of the picture on each face (`src/map_boxes_pixel.glsl`, `tools/projection_mapping/`). The 18 box faces that were set up are covered (`docs/2026-12-07_projector_check_green_frames.jpg`, `docs/2026-12-07_projector_wall_on_boxes.jpg`). Knocking with the real board and the sound were tested and work. Known faults: boxes that stand forward throw a shadow on the boxes above them; the brick joints do not all meet the box edges, because the picture of the wall has four rows and three rows of boxes were lit; the table with the bone is cut out of the picture for now. The positions must be measured again in the room used for the presentation.
- 7 December (at school, afternoon): the technician, Alice, helped me set the projector (Quick Corner in its menu) and explained that a nearer box shows the picture lower, so each distance has to be corrected in the software. I moved the wall and the projector to the floor, about two metres apart, and the 18 faces were measured again (`tools/projection_mapping/measure_n1.py`, `quads_2026-12-07_floor.json`). Each real box now shows one box of the picture, so the bricks are no longer squashed; the top row of the picture is not projected. That is the compromise I accept. I decided that the projector shows only the brick wall; the bone, the grinding and the drinking go on a second screen. Grinding now works with the real board: the board sends how loud its microphone hears, and a loud stroke that is not a knock counts as one grinding stroke (`src/driver_knock_grind_camera.py`, `src/osc_knock_callbacks.py`, readings in `docs/2026-12-07_grind_loudness_readings.txt`). Known fault: loud speech close to the board can also count as a stroke.
- 8 December: the bowl board now works without a cable. I made a new PlatformIO project from the class example and typed the changes myself: a new Bluetooth name, the tilt angle from the three accelerometer values, and the drink message (`docs/2026-12-08_bowl_board_tilt_code.png`, `docs/2026-12-08_bowl_board_upload_success.png`). The first upload did not reach the board, so I uploaded again and checked the serial output. On the battery the bridge first said "Device not found": the power switch on the holder was off. With the switch on, the computer receives the angle over Bluetooth; lying flat the board reads about 7 degrees, because it sits at a small angle in its holder, and when I stood it up the angle went past 100 and the drink message arrived once (`docs/2026-12-08_bowl_board_on_battery_drink_message.png`). TouchDesigner does not use these messages in the main project yet.
- 8 December (later): the drinking step went into the main project. In class Boyd chose the version where the bowl moves: when the real bowl is tipped, the bowl in the picture lifts and tips towards the screen, and the medicine goes down. I placed the operators and Claude wired them and set the values. Both boards were tested with the main project.
- 10 December: the show. The real wall was 18 boxes, six wide and three high, so the top row of the virtual wall was not projected. The projector showed only the wall; the laptop screen showed the bones, the mortar and the bowl. On the day the drinking was changed to nine gulps (three each time the bowl is tipped) and one breath at the end. Boyd's feedback: "Excellent work... You have absolutely covered all of the learning objectives." He did not ask me to change anything.

## My work and AI use


- Mine: the topic and the argument; the rules (three knocks, random order, the wall does not come back); the bone pieces, the table and the first five carved bricks, modelled by hand in Maya; the operator network in TouchDesigner, which I placed and connected myself; the values.
- Written with an AI coding assistant (Claude): the Python callbacks in `src/` (motion of the fragments, dropping bricks, the collapse, dust), the GLSL shader code and the graphics-card setup for the collapse, and the Blender script that cuts the bricks into fragments and carves the other bricks after my five.
- Board input (1 December): I placed the three OSC operators in the network and tested the knock on the real board. The board program, the Bluetooth bridge and the OSC callback were written with Claude, starting from the class example (XIAO to OSC to TouchDesigner). The threshold values were set during my tests.
- Board programs now in use (3 and 8 December): both boards run programs that I typed myself from the class example (`firmware/xiao_knock_mic_ble`, `firmware/xiao_bowl_tilt_ble`), with the class bridge. Claude explained the lines, suggested the tilt and drink lines for the bowl board, and checked my typing. The Claude-written programs from 1 and 2 December are in `ai_drafts_unused/`.
- Sound (7 December): I decided which events have a sound, judged the sounds by ear, and placed the seven operators. Claude searched the archive, cut and layered the recordings to my directions, wired the operators and wrote the lines in the knock code that start the sounds.
- Projection (7 December): I built and placed the wall and the projector, took the photos and judged the result. The technician, Alice, helped me set the projector. I placed the Corner Pin operator. Claude set the output window and the camera values, placed three operators (`map_boxes`, `map_boxes_pixel`, `map_boxes_quads`), read the box corners from my photos, and wrote the mapping shader and the scripts in `tools/projection_mapping/`.
- Grinding by sound and second camera (7 December): I ground the mortar for the readings and decided the layout of the two screens. Claude read the numbers, wrote the grinding-by-loudness code, and placed two operators for a close view of the bone (`cam_bone`, `render_bone`).
- Bowl board (8 December): Claude copied the class project into a new folder at my request, told me which three places to change and gave me the lines for the tilt angle and the drink rule. I typed them into the file myself, uploaded the program, found the power switch problem and did the tests. Claude checked my typing, compiled the project once to look for errors, and read the serial output to confirm what the board was sending.
- Drinking step (8 to 10 December): I decided how the drinking should look and feel (the bowl tips towards the screen, the medicine goes down while the bowl is tipped, nine gulps), placed the twelve operators and did the tests with the real bowl. Claude wrote the drinking code (`he_drv`), wired the operators and set the values.
- Video (11 December): the clips of my actions were filmed at the show. Claude recorded the picture from the final project and cut the video to my directions.
