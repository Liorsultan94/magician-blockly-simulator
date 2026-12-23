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

**Header:** Connect, Virtual port, the MAGICIAN panel, Night/Day (every screen: workspace, log, code, Operation Panel, 3D floor, dialogs, Applications and Lobby; remembered), Back (Blockly and Lobby, to the main menu), Home with a house icon (Blockly only) and Emergency Stop.

**Toolbar:**
- New, Open, Save, SaveAs, Share (website only)
- Start, Stop
- Examples select
- Design select
- Offline, Exit

**Applications screen (`#home`):** shown on every page load, after every sign-in, and by Exit, styled like DobotStudio's main menu. It has three tiles: Blockly, which opens the simulator, Lobby, and Study (challenges; empty for now). **Lior dictates the challenges; never invent any.**

**Workspace:** `#blocklyDiv` (Blockly 2017 build), `#log` (Running Log) and `#code` (General Code).

**`#op` Operation Panel:**
- 3D view at the top. The robot model (block "robot model" in index.html) is built from rounded shapes like the real Magician: black base with a blue light, white turret, two side motors, plate arms with slots, link rods, tool head and a suction cup; standard materials and soft shadows. The groups `turret`, `rear`, `fore`, `tool`, `tip` and `draw()` carry the kinematics; do not change their frames.
- X/Y/Z/R and Joint1–4 dials
- L row
- Gripper, SuctionCup, Laser
- Speed
- 3D view buttons: Trace, View, Reset scene, Setup (table height per tool, cube size, conveyor, color and photoelectric sensors; simulator settings only, never in the .blockly file), Add cube (up to 8 cubes, each a different colour from `PALETTE`; saved with the account). While a cube is dragged, a bin (`#trash`) appears; dropping the cube on it deletes it.
- Save cubes / Restore cubes (second row, asked for by Lior): one arrangement (number, colours, places, turns) that he saves and puts back after a run. Kept in `users/{uid}.cubeSet` (`localStorage['magsim.cubeset']` without sign-in), heights measured from the table. If the arm stands where a cube goes back, it moves to Home.

**JS objects:**
- `api.*` runs the simulation.
- `S` holds the state.
- `ik` and `fk` are the inverse and forward kinematics.
- `phys`, `collide(j)` and `tryPose(j)` handle physics and collisions. `animate` moves in steps of at most 2 mm, so the result does not depend on the frame rate. The whole arm is checked (tool, wrist, forearm, rear arm) against the table, base, cubes and devices.
- `calNow()` holds the measurements (table Z per tool, cube size); `cell` holds the conveyor and the sensors. `lentCal` is what came with a room or a link and is dropped on leaving.
- `preCheck()` writes "Check: ..." warnings to the Running Log at Start, about things that stop or change on the real robot.
- `cubes` holds the cubes.
- `Blockly.BlockSvg.prototype.addSelect` is replaced in index.html (`blockly/` stays as DobotStudio ships it): the original takes the block out of the page and puts it back, and newer Chrome then drops the mouse press.
- `EX` holds the examples (they follow the table height), `EXSET` what each one needs on the table, `loadExample` opens one.
- `TOOLBOX` is the Magician toolbox XML.
- Python generator output must equal DobotStudio's byte for byte. Tests compare it with DobotStudio's own Blockly page.

**Saving:**
- When opened from `file://` (`OFFLINE`), the page uses `showSaveFilePicker`: `*.blockly`, `project_MMDD`, Documents. It falls back to `<a download>`.
- When hosted as a claude.ai artifact, it tries the picker first and falls back to a zip, because `.blockly` is not an allowed download type there.

**Test hooks:** `window.__sim` exposes `api`, `S`, `ik`, `fk`, `run`, `ws`, `loadXml`, `xmlText`, `pyText`, `EX`, `cubes` and more.

## Physics estimates

Not measured on a real robot: table at Z -60, contact tolerance (`PRESS` 5 mm, from his class programs, `TOUCH` 1.5 mm), jaw opening 27.5 mm (`JAW`), belt height, sensor sizes and ranges, speeds. Setup lets Lior type the real table Z and cube size. The cup holds a cube up to 6 mm from the middle of its top, and up to 8 mm with a warning in the Running Log that the real one may slip. When it holds nothing, the log says why and where the nearest cube is.

## Phones and tablets

- 900px and narrower (phones, tablets in portrait): a bottom bar `#mtabs` switches between Blocks, Log & Code and Robot (`body[data-mv]`). Start jumps to Robot.
- 600px and narrower: Port and Linear Rail are hidden so the top bar fits; the toolbar has two rows (buttons, then Examples and Design) and Offline is hidden; the Applications tiles are smaller and side by side.
- Phones sideways (height 500px or less): two-column sign-in card, Lobby list beside the chat, smaller tiles.
- 901px to 1200px (tablets in landscape): Running Log and General Code sit under the blocks, and the panel is 350px with the dials scaled down.
- Google sign-in uses a popup on every device. Redirect is used only when the popup is blocked, because redirect fails when the sign-in domain differs from the site.

## Google sign-in

- Firebase Auth with Google (popup; redirect only if the popup is blocked) and email + password, plus Firestore. Config is in `firebase-config.js`; `null` means no sign-in.
- `GATED` is true only on http(s), outside claude.ai, and when a config is present.
- Loading screen `#boot` (logo and spinner): an inline script in the head adds `html.pre` on http(s) so it shows from the first paint; `bootDone()` fades it out. `localStorage['magsim.signed']` remembers that someone was signed in: on reload they stay on the loading screen until Firebase answers and then see Applications, so the sign-in screen never flashes. Everyone else goes straight to sign-in.
- Saved per user at `users/{uid}`: email, displayName, lastSeen, xml, name, named, cubes.
- Activity log at `users/{uid}/log`: sign_in, visit (page load while signed in), sign_out, run, save, open, new; entries carry `method` (google.com or password).
- Rules are in `firestore.rules`.
- Window sizes are not restored on reload; this is on purpose.

- `programs` (up to 30) and `versions` (up to 15) are in the same `users/{uid}` document, so no new rules are needed. Always write with `{merge:true}`.
- The account is read three times at sign-in. Until it was read, `cloudReady` is false and nothing is written; `#cloudWarn` (Not saving) retries. Keep this: it is what stops a bad connection from erasing the saved program.
- My programs (`#bProgs`, window `#progs`): saved programs and earlier versions. `keepVersion()` runs before a program is replaced; `mayReplace()` asks first.

## Share link (website only)

- Share (`#bShare`, window `#share`) packs the program, name, tool and cubes into the link itself (`#p=1<gzip base64url>`), so nothing is stored in Firebase and no rules are needed. A link is a snapshot; it cannot be updated or withdrawn.
- A visitor (`guest`) sees Blockly without an account, can scroll, zoom and run once per link and browser (`magsim.tried.*`). Every edit control in `EDITS`, any block, any cube and a second Start open the sign-in screen, which has a "Back to the shared program" link. Firebase loads only then.
- After signing in, a new account gets the shared program; someone with a program is asked first (`takeShared`).
- Security: blocks become JavaScript, so `loadXml` runs `checkDom` / `checkTypes` / `checkField` on every program (links, files, rooms, cloud), and room events pass `cleanEv`. Comments never reach the running code. Keep this when adding blocks: a field value may only hold letters, digits, `_ # . + -` and spaces.

## Lobby (website, signed in)

- `#lobby` overlay, opened from the Lobby tile or the Lobby button in the title bar. The button shows a red unread count.
- Online now comes from `presence/{uid}`: a heartbeat every 30 s, and a user counts as online for 75 s after the last one.
- Each person has Message (private chat) and Work together buttons.
- General chat is `chat/{id}`. It is cleared every day at 06:00 Israel time and when it reaches 200 messages: the page writes the clear time to `meta/general.since`, hides older messages and deletes them from Firestore. There is no server timer (Spark plan), so the deletion runs from whichever page is open; until then old messages are only hidden.
- Photos come from the Google profile (`photoURL`, loaded with no-referrer); email accounts show coloured initials.
- Private messages are `dms/{uidA_uidB}/messages`, plus `inbox/{uid}/items/{from}` for unread. An open chat counts as read.
- Shared rooms (`rooms/{id}`, up to 4 people; code under "shared Blockly rooms" in index.html):
  - Requests go through private messages with `type`: `invite` (owner invites), `ask` (ask to join; goes to the room owner), `accepted`, `declined`. The other side gets Accept / Decline in the chat and in a pop-up (`#toast`); nobody enters before accepting. An `accepted` answer joins the asker automatically.
  - Block changes travel as single Blockly events (`rooms/{id}/events`, `Blockly.Events.fromJson(...).run(true)` with events disabled), so two people can edit different blocks at once. The room document keeps a snapshot (`xml`, written 1.5 s after someone's last change) that new joiners load and that repairs a screen which missed an event.
  - Robot and cubes are shared: `scene` on the room document (after a jog, a cube change or a run). Start sends a `run` event with the scene, so everyone watches the same run; Stop sends `stop`.
  - `rooms/{id}/people/{uid}`: heartbeat every 15 s, the selected block (others see a coloured outline with the name) and whether the person is on their own tab.
  - Room bar in Blockly (`#roomBar`): tabs My program / Shared room (the own program is kept in `priv`; the personal cloud save works only on the own tab), the eye button (`#bEye`, list of people; the owner can set View only / Allow editing and Remove), Chat, Leave room. The owner leaving closes the room.
  - View only: blocks are locked (not movable / editable / deletable), the toolbox, New, Open, Examples and Start are off, and nothing is sent.
- All text is shown with textContent. Rules are in `firestore.rules`, already published in the Firebase project.
- Tests use `tests/mockfb.js`, a local stand-in for Firebase, so two pages can chat with each other.

## three.js

Loaded from `three/` in this repository, with the public copy (jsdelivr) as a fallback.

## Hosted copy

- GitHub Pages (from `main`, root): https://liorsultan94.github.io/magician-blockly-simulator/ . Every push to `main` updates it.
- 
A claude.ai artifact titled "Magician Blockly Simulator". It has the `downloads` capability.

## Before handing back a change

Run all the test files and keep them all passing:

- `tests/test_v4.py`
- `tests/test_physics.py` (tools, contact, collisions, alarms, Setup, sensors, conveyor, check before the real robot)
- `tests/test_drag.py` (real mouse: new blocks from every toolbox category, moving blocks, typing in a field, dropdowns, cubes, camera)
- `tests/test_safety.py` (hostile programs, failed account read, My programs, three.js from the site)
- `tests/test_offline.py`
- `tests/test_auth.py`
- `tests/test_mobile.py`
- `tests/test_share.py` (share link: visitor, one run, edits lead to sign-in, hostile links, phone and tablet sizes)
- `tests/test_lobby.py` (two users: online list, general chat, private messages, shared room)
- `tests/test_room_devices.py` (working together from 5 pairs of different screens: request pop-up, room bar, people list, live sync, tabs, shared run, leaving; screenshots in /home/claude/tests/room_devices)
- `tests/test_devices.py` (13 phone, tablet and narrow-window sizes, portrait and landscape: sign-in, Applications, Blockly, Log & Code, Robot, dialog, Night, Lobby; screenshots in /home/claude/tests/devices)
