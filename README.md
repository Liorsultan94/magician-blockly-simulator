# Magician Blockly Simulator

A browser simulator of the **DobotStudio → Blockly** screen for the **Dobot Magician** robot arm. You can practice at home without a robot. Programs are saved as real `.blockly` files that open in DobotStudio in class.

## Run it

**Live site:** https://liorsultan94.github.io/magician-blockly-simulator/ — open it in Chrome or Edge. `Save` writes a real `.blockly` file.


- **Online / from a clone:** open `index.html` in Chrome or Edge. Three.js loads from `three/`, with jsDelivr as a fallback.
- **Fully offline:** use the *Offline* button in the hosted version. It downloads a zip in which three.js is local and `Save` writes `.blockly` files directly through a *Save As* window, as DobotStudio does: `project_MMDD`, type `*.blockly`, opening in Documents.

## What's inside

| Path | What it is |
|---|---|
| `index.html` | The whole simulator: UI, block definitions, code generators, kinematics, physics, 3D view, file save/open |
| `blockly/` | Google Blockly build and `en.js` messages copied from DobotStudio (`C:\DobotStudio\module\blockly`). It is the same version DobotStudio uses, so files stay compatible. |
| `media/` | Blockly sprites, plus the jellyfish logo (`logo.png`, `logo64.png`) |
| `three/` | three.js 0.147.0 and OrbitControls, used by the page and the offline package |
| `examples/Example.blockly` | DobotStudio's own example program |
| `tests/` | Playwright tests: `test_v4.py` (52 checks) and `test_offline.py` (15 checks) and `test_auth.py` (sign-in with a mock Firebase), `test_physics.py` (tools, collisions, sensors, conveyor), `test_safety.py` (hostile programs, account data) and more |

## Features

- Toolbox, categories, block shapes, labels, dropdown values and colour (330) match DobotStudio for the Magician. All 56 `dobot_*` block types are included.
- *General Code* shows the same Python as DobotStudio (`dType.SetPTPCmdEx(...)` and so on).
- Operation Panel has round jog dials. A click moves 1 mm or 1°; holding moves slowly at 20 × Speed% units per second.
- Kinematics:
  - Arm lengths: L1 = 135, L2 = 147, tool offset 59.7.
  - Home is joints (0, 45, 45, 0), which is (259.1, 0, -8.5).
  - Joint limits: J1 ±90, J2 0..85, J3 -10..90, J4 ±90.
- Motion: MOVL, MOVJ and JUMP, with a trapezoid speed profile and SetMotionRatio.
- *Save cubes* remembers how many cubes there are and where they stand; *Restore cubes* puts them back.
- Physics:
  - The suction cup holds a cube only when it touches it. The gripper closes on the middle of a cube. Released cubes fall.
  - The whole arm is checked for collisions, and the block that caused an alarm is outlined in red.
  - Alarms for collisions, joint limits, the workspace edge and the table.
- Work mat with a 10 mm grid, X and Y rulers in mm, and reach arcs (R 163 to 322 mm at table height).
- Cubes can be dragged with the mouse, or double-clicked to type X / Y / Z (Z is the cube's top, the value to use in JumpTo).
- Design switch: *DobotStudio* (identical look) or *Dark* (each DobotAPI folder in its own colour; colours are not saved to files).

- Setup (in the 3D view): the table height measured on your own robot, cube size, a conveyor, a color sensor and a photoelectric sensor. Table height, tool sizes, speeds and sensor ranges start as estimates.
- At Start, the Running Log warns about things that would stop the program on a real robot.
- My programs (website): several programs per account, and earlier versions.

## Google sign-in (website only)

On the website, the simulator opens only after signing in with Google. Each account keeps its own program, its name and the cube positions, so a user continues where they stopped on any computer. Window sizes always start from the defaults. The claude.ai copy and the offline copy have no sign-in.

The site owner can see in the Firebase console:

- each user's name, email and sign-in times (Authentication)
- their saved program and an activity log of sign-ins, runs, saves and opened files (Firestore, `users/{uid}` and `users/{uid}/log`)

The sign-in screen tells users this.

Setup:

1. Create a free Firebase project and add a Web app.
2. In Authentication, enable the Google provider and add `liorsultan94.github.io` to the authorized domains.
3. Create a Firestore database and paste `firestore.rules` into its Rules tab.
4. Put the web app's config object in `firebase-config.js`.

While `firebase-config.js` holds `null`, the site opens without sign-in.

## File format

A `.blockly` file is plain Blockly XML, which is exactly what DobotStudio writes:

```
Blockly.Xml.domToText(Blockly.Xml.workspaceToDom(workspace))
```

DobotStudio keeps its files in `C:\DobotStudio\config\bystore`.

## Tests

```
pip install playwright
python tests/test_v4.py
python tests/test_offline.py
```

The tests expect these paths; adjust them to your machine:

- Chrome at `/usr/bin/google-chrome`
- DobotStudio's Blockly folder at `/tmp/ds`
- three.js unpacked at `/tmp/pk/three/package`
