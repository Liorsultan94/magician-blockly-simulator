# Notes for continuing work on this project

**Owner:** Lior, a mechatronics student. He practises Dobot Magician Blockly at home and uses DobotStudio on Windows 11 in class. Talk to him in Hebrew. The UI text must stay in English only.

## Rules he set

- The look, buttons, menus, block categories and commands must match DobotStudio's Blockly screen, so that he does not have to learn the software again.
- Saved files must open in DobotStudio with a real robot. This is the most important rule.
- Motion and physics must be accurate.
- Do not use images from the internet. Use DobotStudio's own files (`blockly/`, `media/`) or screenshots he sends.
- The logo is the jellyfish in `media/logo.png`.

## Layout of index.html

All of the code is in one file.

**Header:** Connect, Virtual port, the MAGICIAN panel, Night/Day (dark workspace, log and code; remembered), Setting, Home and Emergency Stop.

**Toolbar:**
- New, Open, Save, SaveAs
- Start, Stop
- Examples select
- Design select
- Offline, Exit

**Applications screen (`#home`):** shown on every page load, after every sign-in, and by Exit, styled like DobotStudio's main menu. It has two tiles: Blockly, which opens the simulator, and Lobby, which is a placeholder for now.

**Workspace:** `#blocklyDiv` (Blockly 2017 build), `#log` (Running Log) and `#code` (General Code).

**`#op` Operation Panel:**
- 3D view at the top
- X/Y/Z/R and Joint1–4 dials
- L row
- Gripper, SuctionCup, Laser
- Speed
- 3D view buttons: Trace, View, Reset scene, Add cube (up to 8 cubes, each a different colour from `PALETTE`; saved with the account). While a cube is dragged, a bin (`#trash`) appears; dropping the cube on it deletes it.

**JS objects:**
- `api.*` runs the simulation.
- `S` holds the state.
- `ik` and `fk` are the inverse and forward kinematics.
- `phys` and `checkCollide` handle physics and collisions.
- `cubes` holds the cubes.
- `TOOLBOX` is the Magician toolbox XML.
- Python generator output must equal DobotStudio's byte for byte. Tests compare it with DobotStudio's own Blockly page.

**Saving:**
- When opened from `file://` (`OFFLINE`), the page uses `showSaveFilePicker`: `*.blockly`, `project_MMDD`, Documents. It falls back to `<a download>`.
- When hosted as a claude.ai artifact, it tries the picker first and falls back to a zip, because `.blockly` is not an allowed download type there.

**Test hooks:** `window.__sim` exposes `api`, `S`, `ik`, `fk`, `run`, `ws`, `loadXml`, `xmlText`, `pyText`, `EX`, `cubes` and more.

## Phones and tablets

- 900px and narrower (phones, tablets in portrait): a bottom bar `#mtabs` switches between Blocks, Log & Code and Robot (`body[data-mv]`). Start jumps to Robot.
- 600px and narrower: Port and Linear Rail are hidden so the top bar fits.
- 901px to 1200px (tablets in landscape): Running Log and General Code sit under the blocks, and the panel is 350px with the dials scaled down.
- Google sign-in uses a popup on every device. Redirect is used only when the popup is blocked, because redirect fails when the sign-in domain differs from the site.

## Google sign-in

- Firebase Auth with Google (popup; redirect only if the popup is blocked) and email + password, plus Firestore. Config is in `firebase-config.js`; `null` means no sign-in.
- `GATED` is true only on http(s), outside claude.ai, and when a config is present.
- Saved per user at `users/{uid}`: email, displayName, lastSeen, xml, name, named, cubes.
- Activity log at `users/{uid}/log`: sign_in, visit (page load while signed in), sign_out, run, save, open, new; entries carry `method` (google.com or password).
- Rules are in `firestore.rules`.
- Window sizes are not restored on reload; this is on purpose.

## Hosted copy

- GitHub Pages (from `main`, root): https://liorsultan94.github.io/magician-blockly-simulator/ . Every push to `main` updates it.
- 
A claude.ai artifact titled "Magician Blockly Simulator". It has the `downloads` capability.

## Before handing back a change

Run both test files and keep them all passing:

- `tests/test_v4.py`
- `tests/test_offline.py`
- `tests/test_auth.py`
- `tests/test_mobile.py`
