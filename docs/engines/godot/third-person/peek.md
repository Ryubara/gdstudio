# The peek lean

<!-- new section: the template page is at its size limit and no subpage covers a gameplay lean (gdstudio #1400) -->

## Leaning around cover {#peek}

<!-- new section: 3D Third Person had a gait lean (a pose into the turns, gdstudio #1159) and no gameplay lean; the peek
     lean around cover is a move of the body's step, with input, prediction, puppets and hits (gdstudio #1400) -->

The tactical shooter's lean: hold Q or E and the upper body tilts out past a wall's edge while the feet and the pelvis
stay, so the player sees and shoots around cover showing less of the body. It is not the gait's lean into its
acceleration and turns (`GaitLean`, `gds/Lean_*`, [the gait settings](clips.md#gait-settings)), which is a pose and
cosmetic; this one moves what the game decides with.

**Input.** `lean_left` (Q) and `lean_right` (E) in the project's input map; on a pad, the d-pad's left and right while
aim is held (`lean_left_pad`, `lean_right_pad`, bound beside the weapon switch, which the d-pad does only with the aim
down); on a phone the Lean L and Lean R buttons of `third_person_touch_controls.tscn`. Held or toggled: the player's
Settings > Controls > Toggle lean (`controls/lean_toggle`), else `PeekTuning.input_mode`. `PeekInput`
(`gameplay/player/peek_input.gd`) turns them into the command's held bits `lean_left` and `lean_right` (both at once lean
neither way); a toggled lean stands up when the body may not lean. E was interact and Q the shoulder swap: interact is
F now and the swap is the middle mouse button (the pad keeps its buttons).

**The step.** `CharacterPeek` (`gameplay/character/peek/character_peek.gd`), a module of `Character.step` like the
slide and the prone stance, runs after the move: `amount` goes toward the asked side (-1 left, 1 right) over
`lean_time`, and to 0 while sprinting on the move, sliding, vaulting, lying down or in the air; a death stands it up at
once. The whole lean is the tilt that puts the eye `side_offset` (0.35 m) to the side, never more than `max_angle` (30
degrees) standing or `crouch_max_angle` (45) crouched, about a pivot `pivot_share` (0.55) of the eye's height up:
0.349 m standing, 0.29 m crouched on the template's body. The eye point (the camera's target, where a shot without a
crosshair ray leaves) moves with it (`CharacterCapsule.fit` places it), the body walks no faster than `move_speed`
(1.2 m/s) and turns to the view as an aim turns it, and `PeekShape`, a capsule on the body along the bent spine from
`shape_start` of the bend to a radius above the eye, is enabled: a shot meets it outside the upright capsule and the
hit zones on the bent skeleton answer. On a dressed body the shot hull (0.46 m round the axis,
[the hull](../third-person-hits.md#shot-hull)) is met first and asks the same zones; `PeekShape` takes what leans past
it. Before the lean grows, that capsule (grown by `wall_margin`) is tried at the
whole lean and halved toward the last free share six times when it meets something (`room`); the lean is held at
`room`, so the head and the shape never go into a wall and the feet are never pushed (`CharacterLean.can_take` sends a
leaning body through the full tick). A weapon with no muzzle (a server's body) rolls its `no_muzzle_offset` with the
lean (`CharacterPeek.roll`).

**Online.** The lean is the player's command and state, never cosmetic simulation: two bits of the command's byte 13
(`CommandCodec.G_LEAN_LEFT`, `G_LEAN_RIGHT`), `amount` in `CharacterState.peek` (a predicting client puts it back and
steps it again as it does the slide), and while not 0 one signed byte at the end of the player entry (`F_PEEK`,
`PlayerEntry.peek`; 12 bytes, 13 aiming or leaning, 14 both), so a puppet shows the lean, its eye and its shape
(`CharacterPeek.show`). `NetWire.VERSION` 11 for the lean, 16 for its shot start on the left ([below](#left-shoulder)).
No part of it is culled by distance or by sight: a far player leaning out reads through a scope as a near one does.

**The bend.** `PeekLayer` (a node of `character_dressed.tscn`) makes a `PeekModifier` as the skeleton's first own
child, after the brace and the momentum blend, before the hold's and the aim layer's modifiers. It rolls `chain`
(`pelvis` to `neck_01`, shares 0.2, 0.25, 0.25, 0.18, 0.12) about the way the body faces, turns `keep` (the thighs) back
so the legs and the pelvis's place stay, and solves the roll in two passes so the `Head` bone goes where the step put
the eye. The hold then closes the hands where the bend took the weapon and the aim layer turns the bent chest back onto
the aim. On the template's body the head goes 0.345 m out and the upper body tilts about 34 degrees from the hips (its
hips are 0.91 m up and its head 0.61 m above them, so 0.35 m takes more than the 30 degrees of the eye's pivot).

**Inspector.** `Character` > Peek > `peek_tuning` (`PeekTuning`; the player's `gameplay/player/peek_tuning.tres`):
Lean `enabled`, `side_offset`, `max_angle`, `crouch_max_angle`, `pivot_share`, `lean_time`; Moving `while_crouched`,
`move_speed`; Body `shape_radius` (0.2 m), `shape_start` (0.45), `wall_margin` (0.03 m); Input `input_mode`.
`PeekLayer`: `chain`, `chain_weights`, `keep`, `head`, `disabled` (the body still leans, unbent).

**The cost.** On a tick with no lean and none asked for, the step is one comparison. A leaning body adds one
`intersect_shape` with a capsule a tick (about 7 us headless in the editor build), six more while a wall holds it short,
and the modifier's two passes over five bones on each drawn frame, only while it leans. A held lean places the eye and
the shape again only when the lean, the facing, the eye's height or the tuning changed. Forty bodies stepped by hand,
headless: 25 us a body a tick upright, 37 leaning (crouched: 26 and 37).

A left lean takes the weapon to the left side ([below](#left-shoulder)); with the rifle the arms stay out of the chest
on either lean ([the arms on a rifle lean](#rifle-lean-arms)).

**Proof.** `tests/gameplay/test_peek_lean.gd`: the eye goes 0.32 to 0.37 m to the side with the feet within 1 mm, over
a fifth of a second; both bits lean neither way; the shape stands for the shoulders and the head; a wall beside the body
stops the lean short with the shape clear of it and the feet unmoved; crouched it leans and walks at `move_speed`; a
sprint, lying down, a jump and a death end it; a snapshot puts it back; from behind a wall's edge the lean sees and
shoots a target the upright body cannot, on the server's bare body and on the dressed player; Q and E held and toggled,
the pad's aim and d-pad (no weapon switch) and a touch press lean; the command bits and the entry byte round-trip.
`test_peek_lean_pose.gd`: the head bone goes within 3 cm of the eye's shift with the pelvis and the feet within 1 cm;
aiming while leaning both ways the pistol and the rifle miss the aim by under 3 degrees with both hands within 5 mm of
their places (0.0 mm read); a shot at the leaning head meets the head zone where the upright body has nothing; the camera
goes to the lean's shoulder and back. `test_peek_lean_online.gd`: a predicting client and the server step the same lean
and eye command for command (0 difference), the shots are as many and leave within 10 cm of each other (the client's
muzzle as drawn, the server's rolled offset), and a watching client's puppet leans within one step of the byte, with its
shape on, and stands up with the entry back at 12 bytes, leaning right and leaning left. The capture is
`tools/capture/peek_tour.tscn` (26 s from the game camera: behind a pillar 0.8 m wide, the pistol then the rifle,
standing and crouched, each side shot at a target past the edge; `LEFT_SHOULDER=0` films the weapon right of the head).

- **Approach:** Present the facing the test gave a body (`_present_facing()`) before reading its skeleton as the
  "before" of a move that turns the body to the view. **Watch out for:** `PlayArena.add_player` sets `facing` and not the
  model's turn, so the first lean (which turns the body as an aim does) spun the model half a turn and read the pelvis
  10 cm and a foot 19 cm off. **Seen:** gdstudio #1400, 2026-11-13 (`test_peek_lean_pose.gd`).
- **Approach:** Put an action on a mouse button only after checking that the node reading it sees the event: in
  `PlayerCamera._unhandled_input` the shoulder swap is checked before the click that captures the mouse. **Watch out
  for:** with the swap moved from Q to the middle button, the click branch took the event first and the swap never
  ran (`test_camera_shoulder.gd`). **Seen:** gdstudio #1400, 2026-11-13.
- **Approach:** Time a per-tick module's parts one by one in a loop of thousands of calls before guarding engine calls,
  and skip the whole placement when what it is placed from has not changed. **Watch out for:** a leaning body first
  cost 28 us more a tick than an upright one; writing the capsule's size and the shape nodes' places only on a change
  saved under 1 us, because 9 of the 28 were the GDScript calls of `CharacterCapsule.fit` itself. Skipping the fit at
  a steady lean brought it to 12. **Seen:** gdstudio #1400, 2026-11-13.
- **Approach:** Compare a predicting client's state with the server's by the command's `seq` each side stepped, not on
  the same physics frame. **Watch out for:** the server steps a command a tick or two after the client, so on one frame
  the lean differed by a tick's growth (1/12) while every command matched exactly. **Seen:** gdstudio #1400, 2026-11-13
  (`test_peek_lean_online.gd`).

## The weapon on the left side {#left-shoulder}

<!-- new section: the template's weapons are right-handed and nothing moved them for a left lean; the hold that does is
     its own part, read by the rifle's hold, the pistol's and the server's shot (gdstudio #1435) -->

The template's weapons are right-handed. Leaning left, the head cleared a wall's edge before the muzzle did: aimed
ahead, a whole right lean holds the pistol's muzzle 0.36 m right of the body's middle and the rifle's 0.28 m, a left
lean held them 0.21 m left and 0.03 m right (the rifle still in the right shoulder), so a left peek needed the edge 0.16
to 0.25 m closer and its shot struck the edge it peeked past. Tactical shooters switch shoulders for it; the template
does too, by `CharacterPeek.shoulder_share()` (the left lean as drawn, eased; the step's `amount` for a server's shot):

- **The rifle** goes to the left shoulder: `TwoHandHold.side` mirrors the shoulder's pocket (its x), the gun's turn
  across the body (`LeftShoulder.mirrored()`: the yaw and roll of the turn change sign) and turns the chest toward
  `left_chest_turn` (7.5 degrees, nearly square on; [the arms](#rifle-lean-arms)). The hands stay on their places on
  the rifle, so the right hand reaches across the chest to the grip and the left arm forward to the hand guard; the
  head's sight goal follows the rifle's `AimEye`. The left pocket is `left_pocket_in` (0.04 m) nearer the chest's
  middle than the mirror (gdstudio #1484): mirrored, the stock lay over the left upper arm reaching forward under it,
  its deepest point 32 to 34 mm inside the female's (`upperarm_twist_01_l`) and 6 to 9 mm inside the male's, aimed,
  and crouched at the low ready 43 mm in the male's left thigh; now 8.0 and 5.6 mm (female, standing and crouched,
  aimed), 0.0 (male, aimed), 5.0 and 3.9 at the low ready, with the hands within 0.9 mm of their places, measured over
  the whole body as the sprint test measures it (`BodyClearance.HOLDING`). The pocket and the chest's turn are tuned
  together ([below](#left-shoulder-tuning)).
- **The pistol** goes across the face to the left eye: `LeftShoulder` (a node of `character_dressed.tscn`) makes a
  `LeftShoulderCross` and a `HoldArm` on the right arm right before the hold's support arm; while the pistol is aimed
  (the hold's aim weight, less a reload and the rack) they move the right hand `pistol_shift` (0.19 m) to the left
  across the leaning chest (left and down by the bend's roll) and turn it about the muzzle so the muzzle stays on the
  aim layer's aim point. The support arm runs after them and closes the left hand where the pistol went.
- **A weapon with no muzzle** (a server's body) mirrors its `no_muzzle_offset` sideways by the same share
  (`CharacterPeek.lean_offset()`, after the lean's roll), so a predicting client's shot and the server's leave within
  4 cm of each other on a left lean as on a right one.

Aimed ahead, a left lean now holds the pistol's muzzle 0.361 m left (the right lean's 0.364 m right) and the rifle's
0.269 m (the right lean's 0.305, 2 cm farther out since the stance turns the leaning chest back: [the
arms](#rifle-lean-arms)). The fingers are solved on the weapon, not on the body, so the grip, the trigger finger and
the support hand close on it as they do on the right (0.0 mm from their places in every frame of the way across, but
the female's left hand on the rifle, up to 0.9 mm standing). A pose on each machine from the lean the body already
has: never sent. Off: `PeekTuning.left_shoulder` (the rifle, the pistol and the server's shot), `LeftShoulder.disabled`
(the pistol alone).

`tests/gameplay/test_peek_left_shoulder.gd`: aimed ahead, the left lean's muzzle is within 4 cm of the right lean's
mirrored, both hands on their places and the aim under 3 degrees off, for the pistol and the rifle; the same over a
lean to the left, to the right and upright tick by tick; from one spot behind a pillar a left lean and a right lean
each hit a target past their edge, and neither strikes the pillar, with the pistol, the rifle and on the server's bare
body. Without the hold the muzzle cases and the three pillar cases fail (the left shot struck the pillar). The online
case of `test_peek_lean_online.gd` runs leaning left too. Close-ups: `tools/capture/left_shoulder_closeups.tscn`
(`CLOSEUP_WEAPON`, `CLOSEUP_SIDE`, `LEFT_SHOULDER=0`, `CLOSEUP_BODY=male`). `test_peek_left_stock.gd`: leaning left
with the rifle, aimed standing and crouched and at the low ready, on both prototype bodies, no point of it is over
10 mm inside the body over the lean's way in and held, both hands within 5 mm; the stock's close-ups round the left
shoulder are `tools/capture/left_stock_closeups.tscn` (`CLOSEUP_BODY`, `CLOSEUP_CROUCH=1`).

- **Approach:** Measure where a weapon's muzzle is on both leans, aimed ahead, before choosing how to move it, and
  move only the weapon's place: let the hold's own reach put the hands on it. **Watch out for:** the rifle's chest
  turn mirrored with its pocket (30 degrees, the right shoulder forward) left the left shoulder so far back that the
  left hand stopped 15 mm short of the hand guard; square on (0 degrees) both hands reach (0.0 mm). **Seen:** gdstudio
  #1435, 2026-11-13 (`left_chest_turn`).
- **Approach:** Measure a weapon moved to the other side over the whole body (`BodyClearance.HOLDING`), the arms and
  legs included, not only against the torso the butt's push sees, and move its pocket rather than the arm when an arm
  reaching along the weapon is in the way; name beside each number what it was measured against. **Watch out for:** the
  mirrored pocket put the stock over the left upper arm, which reaches forward under it to the hand guard (on the right
  shoulder that arm is the firing one and hangs clear), 34 mm in; turning the elbow out took 5 mm off it on the female,
  since the stretched arm barely bends, while 4.5 cm in toward the chest's middle cleared it, at 1 cm of the muzzle's
  reach per cm. **Seen:** gdstudio #1484, 2026-11-14 (`left_pocket_in`; a hold read 0.0 mm against the torso with the
  stock 32 mm in the arm, PR #1519).
- **Approach:** Move a weapon to the other side across the leaning chest, along the bend's roll, not level.
  **Watch out for:** a level move put the left lean's pistol 20 cm higher than the right lean's mirror (the bend
  drops the right side on a right lean), and the server's mirrored shot start left 13 cm under the client's.
  **Seen:** gdstudio #1435, 2026-11-13 (`test_peek_lean_online.gd` leaning left).
- **Approach:** Step a close-up capture's body by commands (`CommandDriver.take`, `step()` each tick), not by input
  actions, when the camera moves round it. **Watch out for:** with the actions pressed the player's input turned the
  aiming body to the close-up camera's view, so the body spun as the camera went round the hands. **Seen:** gdstudio
  #1435, 2026-11-13 (`left_shoulder_closeups.gd`).

### The pocket and the chest's turn together {#left-shoulder-tuning}

<!-- new section: two fixes tuned the left shoulder apart (#1436's chest turn, #1484's pocket) and each measured its
     own number alone; together they broke the left hand's reach, so the joint tuning needed its own place -->

`left_chest_turn` and `left_pocket_in` pull against three measures at once on the female (the male passes all of them
in every case below): the stock in the left upper arm (`test_peek_left_stock.gd`, at most 10 mm), the left hand's gap
to the hand guard (5 mm, there and in `test_peek_left_shoulder.gd` and `test_peek_lean_pose.gd`) and the left lean's
muzzle against the right lean's mirrored (4 cm). More pocket in clears the stock but brings the muzzle in; more turn
takes the muzzle out but pulls the left shoulder back from the hand guard. The right arm stays out of the chest
(`test_peek_lean_arms.gd`, 0.0 mm) at every pair here, 5 degrees included. Measured on the merged branch of
gdstudio #1505 (with #1519), the female standing aimed, the worst over the lean's way in and held:

| Turn (deg) | Pocket in (m) | Stock in (mm) | Left hand off (mm) | Muzzle gap (cm) |
| --- | --- | --- | --- | --- |
| 10 | 0.045 | 4.0 | 5.4 (fails) | 3.8 |
| 10 | 0.04 | 7.7 | 5.2 (fails) | 3.4 |
| 10 | 0.035 | 11.6 (fails) | 3.0 | 2.9 |
| 9 | 0.045 | 4.1 | 3.6 | 3.9 |
| 8.5 | 0.045 | 4.2 | 2.8 | 4.0 |
| 7.5 | 0.045 | 4.3 | 1.0 | 4.05 (fails) |
| **7.5** | **0.04** | **8.0** | **0.9** | **3.6** |
| 7.5 | 0.035 | 11.7 (fails) | 0.0 | 3.1 |
| 5 | 0.045 | 4.9 | 0.0 | 4.3 (fails) |

7.5 degrees and 0.04 m keep the widest margin on all three (2 mm, 4 mm and 4 mm). The left hand's gap does not grow
evenly with the turn: the arm is near `arm_stretch`, and a millimetre of reach is lost or found where the elbow's
bend starts.

- **Approach:** Tune two numbers that move one pose together, on the tree that has both, and run every test that reads
  that pose (here the left stock, the arms, the left shoulder's muzzle and hands, the lean pose) at each pair before
  choosing. **Watch out for:** a probe of the other pull request's number on top of yours that reads only your own
  measure: #1519 probed #1505's 10 degrees with its pocket and read the stock (4.3 mm) and the muzzle, not the left
  hand, which the pair left 5.4 mm short; the code merged with no conflict and three suites failed. **Seen:**
  gdstudio #1505 after #1519, 2026-11-14 (`left_chest_turn` 7.5, `left_pocket_in` 0.04).

## The arms on a rifle lean {#rifle-lean-arms}

<!-- new section: the peek page said how the body bends and the weapon changes sides; nothing covered how the rifle's
     stance meets the bend, which put the right arm into the chest (gdstudio #1436) -->

Aiming the rifle and leaning, the right arm went into the chest: 29 to 42 mm crouched, 4 to 47 mm standing on a right
lean, and 31 to 72 mm on a left one, while the upright aim had none (`BodyClearance.arms_in_torso()`, both prototype
bodies). The cause was two turns of the chest that do not know about each other. The bend rolls the chest about the
model's front (about 60 degrees at `spine_03` for the eye's 0.35 m); the rifle's stance then raises a chest that leans
more than `aim_lean_limit` the short way, about the axis between the chest's up and the world's, and on a chest the
crouch bends forward that axis is a diagonal: the raise swung the shoulders round to 55 to 58 degrees from the front
standing and 78 to 84 crouched, against the hold's `chest_turn` of 30. The stance had set that turn first, read from
the chest's forward axis, which the roll leaves pointing ahead, so it saw nothing wrong. With the left shoulder
forward of the gun, the grip was ahead of the right shoulder and to its left, and the arm reached across the chest.

Now the stance turns the chest again after the raise (`two_hand_stance.gd`, `_turn_back`), by the lean's share (the
character's drawn lean either way; `TwoHandStance.lean_share` for a figure posed by hand): it reads the turn from the
shoulders' line (the chest's side axis) and turns the spine and the head back by what is left to the hold's turn
(`chest_turn`, or `left_chest_turn` by `side`), as the first turn does. An upright body is left as it was. On the left
shoulder the right hand still reaches across the chest, and there two more things take the arm out: the right elbow
points toward `RightPoleLeft` (a marker of `two_hand_hold.tscn`, high and forward of the chest) by `side` instead of
`RightPole` (`HoldBones.pole()`), and the chest stands at `left_chest_turn` 7.5 degrees, the right shoulder a
little forward (with the mirrored pocket, square on, the female's right arm was still 3 to 8 mm into her chest; at 15
the left hand came 1.3 mm off its place; with `left_pocket_in` the arm is out from 5 degrees, and the turn is chosen
with the pocket: [together](#left-shoulder-tuning)). Every case now measures 0.0 mm, both hands stay on their places
(under 1 micrometre) and the aim layer keeps the muzzle on the aim. A pose on each machine from the lean the body
already has: never sent.

`tests/gameplay/test_peek_lean_arms.gd` reads the drawn pose after the hold's modifiers for twelve updates, upright and
leaning each way, crouched and standing, on both bodies: no vertex of the upper arms and forearms (the hands, which
hold the rifle, and the shoulder's own skin within `BodyClearance.SHOULDER`, 8 cm of the upper arm's bone, left out)
deeper than 4 mm in the torso's skin, nor the rifle more than 10 mm; on the old hold it fails 9 times. The tour films
it from the front too (`PEEK_VIEW=front`, `PEEK_BODY=male`).

- **Approach:** After every modifier that turns the chest another way (a raise, a lean), read the shoulders' line, not
  the chest's forward axis, and turn back to the hold's chest turn last. **Watch out for:** a roll about the front
  leaves the forward axis ahead, so a stance that reads it sees no turn while a later raise of the rolled chest swings
  the shoulders 25 to 54 degrees past it; moving the right elbow's pole, letting the pocket follow the lean and canting
  the gun with the roll each left the arm 20 to 60 mm in the chest, since the grip was across it. **Seen:** gdstudio
  #1436, 2026-11-13 (a probe modifier after each of the skeleton's modifiers found the turn in `PeekBend` and the
  stance).
- **Approach:** Measure an arm in the body with the arm's own skinned vertices against the torso's skin alone (a ray's
  crossings with the torso's triangles), leaving out the shoulder's skin near the upper arm's bone. **Watch out for:**
  the shoulder's skin meets the chest's in every pose, so counted it read 12 to 24 mm on the upright aim and hid the
  lean's own 30 mm. **Seen:** gdstudio #1436, 2026-11-13.
- **Approach:** Aim a capture tour's shots at the middle of their target and print where each one meets it.
  **Watch out for:** the peek tour's crouched shots met the boards' lower edge (0.5 m below the middle at 10 m), so a
  10 degree change of the left shoulder's chest turn made the crouched left shot miss below; the pitch is now
  `CROUCHED_PITCH`. **Seen:** gdstudio #1436, 2026-11-13.
- **Approach:** When tuning or testing a rifle lean's head position, account for the stance's raise pulling the drawn
  head back from the bend's roll, and cross-check any head-placement or camera change against the eye point and
  [Actions while leaning](#lean-actions). **Watch out for:** the rifle stance's raise undoes most of the lean's roll,
  so on a rifle lean the drawn head sits 12 to 14 cm from the step's eye point and camera (where the pistol and empty
  hands stay within 3 cm); keeping that offset vs. moving the camera or stance is an open design call. **Seen:**
  gdstudio #1585 (PR #1593), 2026-11-17.

## Actions while leaning {#lean-actions}

<!-- new section: the page covered the lean's bend, the weapon's side and the rifle's arms; nothing said what an action
     over the upper body does to a leaning head, which the maintainer found by playing (gdstudio #1575) -->

A peek is for looking past cover, so the head (and the camera on it) stays where the lean put it while the hands do an
action. On main it did not: every upper-body action is a one-shot that owns all bones from `spine_01` up, the neck and
the head among them (`WeaponLayers`' reload, `RackLayer`, `MeleeLayer`, the action one-shot's upper-body clips with
their `UseTurn`), and the aim layer gives way to it (`AimLayer`'s spine turn and level head fade out by a reload's
share, a blow raises no aim, an item's use and a switch lower it). The bend rolls whatever is left, so the head went
where each clip put its own. Measured from the pelvis in the model's frame, leaning, aimed, the worst drawn frame
(`test_peek_lean_actions.gd`, female body):

| Action | Main: moved, turned | Now |
| --- | --- | --- |
| Pistol reload | 32 to 39 mm, 72 to 77 deg | 0.02 mm, 0 deg |
| Pistol melee, fists punch | 66 to 177 mm | 0.02 mm, 1.7 to 2.9 mm |
| Bandage (pistol, rifle, fists) | 70 to 240 mm, 36 to 64 deg | 0.03 to 1.1 mm, under 0.3 deg |
| Rifle reload, melee | 38 to 100 mm, 26 to 68 deg | under 0.6 mm |
| Pistol shot | 10 mm, 1.8 deg (one frame) | 1.6 mm |

Now the lean holds the trunk and the head through the action, by `PeekHold` (`PeekLayer.hold_share()`): how far the body
leans, eased, while the hold is on. It comes on whole in the update the action begins (the clip has no weight yet, and an
item's use counts from its first tick, since its `UseTurn` turns the chest before the tree shows the clip), stays on
until the action is over and the aim it lowered is back, then lets go over `PeekTuning.action_release_time` (0.15 s).
A switch holds the old weapon's pose while it goes down and lets go as the new one comes up. While it is on:

- `PeekModifier` keeps the clips' turns and places of `spine_02` up to the head from before the action, and of
  `spine_01` in the skeleton's space (the pelvis stays the legs', whose sway `AimBrace` keeps off an aim).
- `AimLayer` keeps its three shares (spine turn, level head, upright) as they were, freezes the spine's turn
  (`AimOffsetModifier.freeze_turn`: the kept turn otherwise followed the muzzle the hands swing) but for a shot, keeps
  the turn on the last muzzle through a switch to the fists, and the head keeps its turn toward a rifle's sights
  (`AimHeadModifier.sight_hold`) where a blow swings them.
- The rifle's stance keeps its chest turn (`TwoHandStance._chest_weight()`), raise and carry against a blow or the left
  hand's use.

A switch to or from the rifle is held by the rifle's stance itself (gdstudio #1585, `StanceSwitchPose`). On a lean the
stance moves the head 12 to 14 cm from where the bend alone puts it (its chest turn about the model's up axis and its
raise of a chest the bend rolls), and through a switch two holds let go of that at once along their own curves:
`PeekModifier` of the clips' turns it kept (with the hold's share) and the stance of its turn and raise (with the arms'
weight, as the loadout lowers the gun), and the aim layer eased its shares a third time. The head went 32 to 36 mm off
the straight way between the two stances leaving the rifle on a left lean, 104 to 109 mm bringing it up on a right
lean. Now, while the next weapon comes up (`PeekHold.stance_draw`), `PeekModifier` and the aim layer's trunk keep
nothing and the stance blends the spine, the neck and the head from the trunk it is given toward the pose drawn just
before (its own output while the rifle was in the hands, or the other weapon's held trunk it was given), by the hold's
share, then turns the spine about its first bone so the head is on the straight way between the two (bone by bone it
went round an arc, 9 mm off). Putting the rifle away the blend goes with the draw; bringing it up the hold stays on
until the rifle is up (its aim comes up with it) and lets go over `action_release_time`. The stance's turns are
weighed past that pose by its influence (the arms' weight), so the influence brings them back to it. 4 to 7 mm now, both
leans, both bodies, the way there and back.

The arms keep each clip's own. The library's pistol reload held the gun beside the head for a head that drops to it,
so on a left lean it sat over the held head (the right hand 14 cm over the head bone, the muzzle 29 to 31 cm); the
pistol's reload is our own since gdstudio #1584, worked in front of the chest with a level head, and one clip serves
both leans and upright: the hand 47 mm under the head bone at most leaning left, the muzzle under the chin (the
template's `assets/animation/pistol/README.md`, `test_pistol_reload_height.gd`). `PeekTuning.action_hold` off is the
old look. The capture is `tools/capture/peek_action_tour.tscn` (`PEEK_HOLD=0`, `PEEK_VIEW=side`, `PEEK_ONLY`,
`PEEK_BODY`; it reloads the pistol upright first).

Not held yet: the pistol's switch to the fists leaves the straight way by 8 to 12 mm (the clips' trunk and the aim
layer let go along different curves).

- **Approach:** Hold a pose through an action by keeping the inputs to the modifiers from the update before it began
  (the clip's local turns, each modifier's share), switched on whole at the action's first update, and let go only when
  what the action lowered is back. **Watch out for:** blending the kept shares in by the action's own fade multiplied
  the fade twice (the head weight dipped to 0.75 and the head turned 11 to 18 degrees at the ends); a kept local turn of
  `spine_01` rode the idle's pelvis sway (9 mm over a bandage); and the first update of a use already had its
  `UseTurn`, so a hold switched on a frame late kept the turned chest (5 to 30 mm for the whole use). **Seen:** gdstudio
  #1575, 2026-11-17.
- **Approach:** Shape an upper-body clip that plays under a held lean by the world's up on both leans as well as
  upright, against the head bone, for the hand and the weapon's highest point, and keep what is held near the body's
  middle and low. **Watch out for:** the lean's roll lifts the side away from it, so a gun at the right shoulder rose
  23 cm against the head on a left lean while it stayed 9 cm under it upright; moving it to the middle lifted it on
  the right lean instead; and on a left lean the hand peaked where the reload fades in and out, as the pistol's cross
  to the left eye gives way by the reload's weight faster than a clip on the library's pace brings the gun in.
  **Seen:** gdstudio #1584, 2026-11-17 (`build_pistol_reload.py`: the move to the middle over the fades, the way back
  later).
- **Approach:** Read a bone's drawn pose only inside `skeleton_updated`, and keep a frame's last update when several come
  in one frame. **Watch out for:** read after the update, the skeleton showed the clips' pose with no modifier: a
  reference taken there put the lean's 0.3 m into every reading. **Seen:** gdstudio #1575, 2026-11-17.
- **Approach:** Aim a cosmetic aim layer along the view's ray from the eye in every tick, the shot's tick too.
  **Watch out for:** in the tick a shot leaves, `Character.aim_ray()` is the shot's ray from the camera beside the
  shoulder, so the aim point jumped for one update and the head and the spine with it (a centimetre, 1.8 degrees) at
  every shot, upright as well (`AimLayer._view_ray()`). **Seen:** gdstudio #1575, 2026-11-17.
- **Approach:** Hold a pose through a change that several modifiers make with one blend after them, from the pose
  drawn before toward the live one, turning the chain so the end bone stays on the straight way; switch the other holds
  off meanwhile. **Watch out for:** easing each part by its own weight (the clips' turns by the hold, the stance by the
  arms, the aim layer by the hold again) bent the head's way 32 to 109 mm; matching the weights left 15 to 37 mm, since
  a leaning chain's turn is not linear in its weight; a modifier's `influence` blends a blend inside it again (take it
  past its pose by `1 / influence`). Turning the chest about its own axis held the head too but moved the right lean's
  muzzle 10 cm out and the arms into the chest. **Seen:** gdstudio #1585, 2026-11-17.
