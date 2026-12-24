# Running GdUnit4 and long test runs

<!-- new section: the testing pages cover how fast a suite is and what leaks at exit; nothing held how to run a whole
GdUnit suite on a shared machine (fresh checkouts, time limits, logs, what to run before a push) -->

A whole Deadnight suite is about 3,400 cases and runs for most of an hour, on a machine that other agents share. CI runs
it headless, in shards (`godot --headless --path game --fixed-fps 60 -s res://addons/gdUnit4/bin/GdUnitCmdTool.gd -a
<suite> -c --ignoreHeadlessMode`); a run that needs a window goes through `gds godot` ([No focus](no-focus.md)). What a
leak at exit means is in [Leaks at exit](test-exit-leaks.md), how to make a suite fast in [Test speed](test-speed.md),
what a window on a runner can judge in [Windowed GdUnit on a Linux runner](windowed-gdunit-on-linux.md).

## A fresh checkout {#fresh-checkout}

- **Approach:** Before the first GdUnit run in a checkout made by hand (a worktree, a baseline of `main`), run `gds
  workspace init` (it installs the pinned addons in every checkout and worktree), then `godot --headless --path game
  --import` to the end, logged to a file with its exit code read; a worktree from `gds issue start` has them already.
  **Watch out for:** the addons are git-excluded, so a hand-made worktree has none: `GdUnitCmdTool.gd` is "File not
  found", a windowed run exits 1 with no test result and reads as a failing suite, and an import cut short by `| tail`
  looked done. **Seen:** Deadnight, 11-01 to 11-05 ("exit 1 and no `Overall Summary`" is a run that never started);
  gdstudio #952, 11-10 (no `godot/addons/gdUnit4`; #1128: `gds issue start` installs it); #1274, 11-12 (the kit's
  `godot/`: `GdUnitTestCIRunner` not found until `--path godot --import`).
- **Approach:** After every merge of main or checkout that adds a `class_name` script, run `godot --headless --path
  game --import` before any test, capture or soak, give each windowed run a `--timeout` (or a `quit()` watchdog timer)
  and read the first minute of its log for `Parse Error`. **Watch out for:** the global class cache is rebuilt only by
  an import, so scripts naming the new class fail to compile (GdUnit: `Could not find type`); headless `-s` tools
  still work (they load by path), a windowed run waits instead of exiting (20 minutes, no PNG), and a soak counted its
  chunks that failed to compile as nights of round 1. **Seen:** Deadnight, 2026-11-01; Deadnight, 2026-11-03 (soak
  after `gds merge-main`); Deadnight, 2026-11-05 (`TouchStick`) (fix: import after the merge; a median of 1 is a
  crashed run; no `SHOT` line after a minute is stuck, not slow).
- **Approach:** After restoring game files by copy (a baseline checkout, a kept game), wipe `.godot` and the build and
  run a full fresh import before any export or suite. **Watch out for:** `Copy-Item` keeps the old mtime, so Godot's
  incremental import treats the restored scripts as unchanged and the next incremental export packs stale or
  parse-error scripts. **Seen:** oc-zombie, 2026-12-23 (fix: the wipe and the full import before the export).

## The command line {#command-line}

<!-- new section: the page covers fresh checkouts, logs and what to run before a push; nothing covered the command
     line's flags or how a parse error ends a whole run -->

GdUnit4's scene runner sets the project's physics tick rate when it is made: a test that changes
`Engine.physics_ticks_per_second` sets it after `scene_runner()` and puts it back in `after_test`
([Test speed](test-speed.md#time-driven-values)).

- **Approach:** Run GdUnit4 headless as `godot --headless --path game -s res://addons/gdUnit4/bin/GdUnitCmdTool.gd -a
  res://tests -c --ignoreHeadlessMode`, without `-d`, under a short `timeout`, with the output sent to a file whose
  tail you read. **Watch out for:** GdUnit4 refuses a headless run without `--ignoreHeadlessMode` (exit 103); with the
  documented `-d` a script error or a parse error stops the engine at a `debug>` prompt nobody answers, so the log
  fills with `Debugger Break` (or, through a grep, with nothing) until the outer timeout and Godot processes stay
  behind; a run silent for a minute is a stuck debugger. A test of a symbol that may be missing reads it dynamically
  (`get_script_constant_map()`). **Seen:** Deadnight, 2026-11-01 (without `-d` script errors become failures);
  Deadnight #1323, 2026-11-06 (twice 3 minutes on a `get_script()` call in a suite).

- **Approach:** Add `--fixed-fps 60` to the command of a game whose tests step physics ticks (the template job, a
  game's `ci.yml` and `templates/repo/AGENTS.md` have it). **Watch out for:** it makes each frame one tick and removes
  the wait for the clock, so a suite that loops on `Time.get_ticks_msec()` times out; the reason and the numbers are in
  [Test speed](test-speed.md#what-makes-a-suite-run-at-the-clocks-speed); without it a suite that steps a rig by hand
  and also awaits physics ticks reads a free-running clock and fails where CI passes. **Seen:** gdstudio #916,
  2026-11-10; gdstudio #1087, 2026-11-11 (a camera swap suite run by hand without the flag: 6 of 15 cases about 0.8
  degrees off, all green at `--fixed-fps 60` and in `gds template test`; the command at the top of this page now has
  the flag).
- **Approach:** Run the kit's own Godot project (`godot/`, the shared addons' suites) without `--fixed-fps`, as the
  kit's CI does; the flag is for a game's and a template's suites. **Watch out for:** several of the kit project's
  suites wait on the real clock, and `--fixed-fps 60` ran their frames without waiting, so they failed on a run whose
  code was fine. **Seen:** gdstudio #1183 (PR #1214), 2026-11-11.

- **Approach:** Never name a local variable or parameter of a test `before` or `after` (nor any other function of
  `GdUnitTestSuite`: `assert_*`, `auto_free`, `await_*`, nor a global function: `snapped`, `free`); grep a new suite for
  them, and for a local named like one of the script's exports, before its first run. **Watch out for:** the project
  turns a shadowed name into a parse error, so four suites did not load; `gds check scripts` and `gds template test`
  name them at parse. **Seen:** gdstudio #881 (`was`), #924, #887, #1013, #904 (`ticks_before`, `later`), #965
  (`next_up`), #1047, 2026-11-10; #906, #907, #909, #1127, #970 (`before`), #1337 (`after`), 2026-11-11; a game
  script too: #1336, 2026-11-12 (a parameter `amount` beside an `amount()`, a local `free`); #1400, 2026-11-13 (a
  test's local `snapped`); #1435, 2026-11-13 (`side`, `roll`; a helper moved into a class with a `top` field).

- **Approach:** Wrap the call that makes a script error on purpose (a watchdog test) in
  `await assert_error(func() -> void: <the call>).is_runtime_error("<Godot's exact message>")`, then assert what the
  code under test did after it. **Watch out for:** GdUnit4 6.2 reports any `SCRIPT ERROR` raised during a test as a
  failure of that test ("Godot Runtime Error !"), even when the code under test caught it and carried on as designed;
  the assert takes the entry out of the error monitor. **Seen:** gdstudio #965, 2026-11-10 (the task watchdog's tests:
  a task's `update()` calls a method on `null`).

- **Approach:** Check that an assertion exists on GdUnit's assert class before using it; for "not approximately equal"
  write `assert_bool(is_equal_approx(a, b)).is_false()`. **Watch out for:** `assert_float(x).is_not_equal_approx(...)`
  does not exist: the case ends in a runtime error ("Nonexistent function") at that line, not a failed assertion, and
  everything after it in the case is skipped. **Seen:** gdstudio #1046, 2026-11-11 (the throttle suite's catch-up case).

- **Approach:** Select a suite by its file (`-a res://tests/x.gd`), and read the summary's count of test cases (and
  `grep -c STARTED`) as well as the exit code. **Watch out for:** `-a res://tests/x.gd::test_y` is not GdUnit's form
  of a filter here, nor is `x.gd:test_y`: nothing ran and the exit code was 0 in 2 s, and no failure reads as a
  pass; `-i <suite>:<case>` skips that case (`GdUnitTestCIRunner.is_skipped`), so it ran the rest. To run one case,
  give `-a res://tests/x.gd` and an `-i res://tests/x.gd:test_other` for each other case. **Seen:** Deadnight,
  2026-11-04 (fix: run the suite and read the count); gdstudio #1252, 2026-11-11 (`:` and `-i`); gdstudio #1213,
  2026-11-11 (one case of the 9-minute pistol hold suite); #1554 (PR #1555), #1379 (PR #1557), 11-14 (`suite.gd:test`
  ran nothing).

- **Approach:** After a full run, find each new suite by name in its list (`gds template test` prints one line a
  suite), and write a new test file with LF line ends. **Watch out for:** two new suites written with CRLF ends ran and
  passed when named with `-a`, but the folder scan (`-a res://tests`, what CI and `gds template test` run) skipped both
  without a word: 193 suites passed and neither was among them. Git stores them with LF, so a fresh checkout scans
  them; the working tree that `gds template test` copies does not. **Seen:** gdstudio #1073, 2026-11-11 (`file` named
  the two; converted to LF); gdstudio #1203, 2026-11-11 (gdformat on Windows rewrote a new suite it reformatted with
  CRLF ends; git's warning at commit named it; converted to LF before the full run); #1037, 11-11 (five files); #1577,
  2026-11-17 (gdformat again, on `test_slide_exit_blend.gd`).

- **Approach:** Measure a frame's pose on `Skeleton3D.skeleton_updated` (after the tree and the modifiers), and read
  the clip's time there from the tree (`parameters/<node>/current_position`), not from the body or a clock; measure
  where a node is drawn against that pose after the frame
  ([Measuring it](physics-interpolation.md#measuring-it)). **Watch out for:** bones read before that signal, or set
  from a node that runs after the tree, show the frame before: a planted wrist read 67 mm off for each frame of lag at
  4 m/s; and a physics-interpolated node placed in that update reads in step there while it is drawn a frame behind
  the skin (the rifle at 0 mm in the signal, 0.7 m apart drawn). **Seen:** gdstudio #1037 (PR #1239), 2026-11-11
  (`test_vault_contacts.gd`); #1347, 2026-11-13 (bones read after awaiting the update predated the modifiers);
  #1473, 2026-11-13 (`test_held_weapon_drawn.gd`).

- **Approach:** To iterate on one suite, keep a game (`gds template test <t> --keep`), copy the files you change into
  its `game/` and rerun that suite there with the command line above; make a fresh game for the full run before the
  push. **Watch out for:** each `gds template test` makes, imports and parses a whole game before its first suite, so a
  loop of fresh games for one suite spent minutes a turn; a kept game holds the code of when it was made, so the last
  run starts from the working tree again. **Seen:** gdstudio #1252 (PR #1269), #1085 (PR #1274), #1100 (PR #1261),
  2026-11-11.
- **Approach:** To read a suite's own `print` lines (a probe's numbers, a measured margin), run it in a kept game with
  the command line above and read its log. **Watch out for:** `gds template test` prints one line a suite and none
  of what the suite prints, so a number the suite logged is not in its output even with `--suite`. **Seen:** gdstudio
  #1554 (PR #1555), #1379 (PR #1557), 2026-11-14.

- **Approach:** To score a change on a few suites in a kept game, give each suite its own `-a` on the one command
  line, remove `reports/` first, and read the failures from the `<failure>` entries of
  `reports/report_1/results.xml`; make a new kept game after `gds merge-main`. **Watch out for:** the console log
  of five suites is 20 KB with the failure lines cut short, and a kept game three merges old ran tests that the
  merged branch no longer has in that form. **Seen:** gdstudio #1084 (PR #1171), 2026-11-11 and 11-12 (five hold
  suites scored each solve in 4 minutes).

- **Approach:** When a run ends with no failure and no tests, read the top of the log for a `Parse Error` first, fix
  the one script, and check that the executed-suite count matches the folder; before moving constants into a resource,
  grep the tests for `^const .*<MovedClass>\.`. **Watch out for:** one test script that does not parse stops the scan
  of the whole run, not only its suite (exit 105, no `STARTED` line): gdformat rewrote a multi-line lambda inside a
  call into a form Godot refuses, and `const TOTAL := HudFuel.IN_TIME + ...` became a call once the constants moved
  into a `.tres`, so the whole `tests/ui` folder did not run and no test was red. **Seen:** Deadnight, 2026-11-01 (a
  named helper in place of the lambda); Deadnight #415, 2026-11-02 (the `const` became a function).

- **Approach:** Read the first failure of a test and fix that: only the first failing assertion of a test is evidence;
  guard the line after an assertion that can fail (`continue` on an empty path). **Watch out for:** once an assertion
  fails the later ones in the test are reported as failing too, even when the values match ("Expecting 'x' but was
  'x'"), and a failed assertion does not stop the test, so the next line read `points[-1]` of an empty path and raised
  an engine error that hid the cause. **Seen:** Deadnight, 2026-11-02 (a scoreboard suite); Deadnight, 2026-11-03 (a
  navigation test).

- **Approach:** In a test that sets `get_tree().paused = true`, wait with `await get_tree().create_timer(seconds,
  true).timeout` (the second argument ignores pause) and reset `paused = false` in `after_test`. **Watch out for:**
  GdUnit4's `await_millis` timer is not an always-processing node, so it stops with the tree and the test never
  finishes; the headless run sat until the outer timeout. **Seen:** Deadnight, 2026-11-01 (fix: a pause-proof timer
  and the reset in `after_test`).

## Time limits, logs and summaries {#logs}

- **Approach:** Give a long run `gds godot --timeout 3500 -- ...` with a shell timeout above it, in the background, or
  split the suites into chunks that each fit; read the log for `did not finish within` before its summary. **Watch
  out for:** `gds godot` stops Godot after 900 s by default, apart from the shell's `timeout`; a helper that keeps
  only `PASSED` and `FAILED` lines cannot tell "all passed" from "stopped half way" (150 suites had not run).
  **Seen:** Deadnight #683, #690, 2026-11-03 (fix: `--timeout`; the helper prints the stop line and compares the
  `Run Test Suite` count with the `test_*.gd` files asked for).
- **Approach:** Give each run its own raw log at an absolute path in the scratch folder, end it with a `FINISHED`
  line, wait on that same path, and read `Overall Summary` from the raw log after the run (exactly one); keep any outer
  `timeout` longer than the run. **Watch out for:** two overlapping runs wrote one fixed log (a pass and a failure, no
  way to tell which code); an outer `timeout 590` killed Godot while `| grep | head` still exited 0 and left an empty
  log; a relative log name landed in the worktree; `| tail` and `| sed` hide the exit code and buffer. **Seen:**
  Deadnight #991, 2026-11-04; Deadnight, 2026-11-04 (fix: `grep -c "Overall Summary"` must print 1, else the run is
  repeated alone; `git status` after a killed command); oc-zombie #22, 2026-12-24 (a background run's completion was
  judged from its log tail while a 600 s timeout had killed it mid-soak).
- **Approach:** Read the log above the exit line before judging a GdUnit run: 100 is failed tests, 101 warnings, 103
  headless not supported, 104 Godot version not supported, 105 a script error while discovering the tests (a test or a
  script it loads does not parse). **Watch out for:** exit 105 was filed as "a crash or a stop, not measured further"
  though nothing had run; the errors are in the log above `Abnormal exit with 105`. **Seen:** Deadnight, 2026-11-05
  (fix: the script was repaired and the suite rerun; on `main` the suite exited 100 with the real failures).
- **Approach:** Quote each suite's own `Statistics` line (`2/10/5 test cases, 0 failures`), say what a number counted
  (`287 fault lines`, not `287 faults`), keep the logs, case lists and `results.xml` of a measurement until the pull
  request has merged, and have a sentence about "main" or "CI" name the run ids it rests on (`gh run view <id> --json
  jobs`). **Watch out for:** a runner cut with `head -8` showed one suite's summary for three, and the raw logs were
  deleted for disk before CI passed; a page said main's shard failed a step it had passed, from two red runs and none of
  the green, and the list behind two case counts (596 against 595) was gone. **Seen:** Deadnight #987, 2026-11-04;
  Deadnight #1231, 2026-11-05 (fix: compare runs by their case lists; `SCRATCH.md` `Can go:` names a log after the
  merge).
- **Approach:** For orphan nodes, run `gds template test <t> --keep` and read the `N orphans` count under each
  `Statistics:` line in the kept folder's `gdunit.log`. **Watch out for:** the per-suite `ok` lines print cases,
  failures and seconds only, and the log is kept only when the run fails, so a green run says nothing of the orphans
  it left. **Seen:** gdstudio #924 (PR #954), 2026-11-10 (read again in `template_test.py` for gdstudio #1003).
- **Approach:** To find what a suite leaves alive at exit, keep a game (`gds template test <t> --keep --suite <s>`)
  and run GdUnit's command line on its `game/` yourself with `--verbose`, one suite and one log at a time:
  `Leaked instance:` names the objects, `Resource still in use: res://...` the scripts. Then cut the suite's cases and
  the game's scripts ([the typed array pattern](test-exit-leaks.md#typed-array-export-and-self-cast)). **Watch out
  for:** `gds template test` says only that leak lines exist; a list of scripts alone (GdUnit4's, the autoloads') with
  a few bare `RefCounted` and `RegEx` is that engine pattern, not a node a test forgot. **Seen:** gdstudio #1236,
  2026-11-11.
- **Approach:** To read what a suite prints (measured numbers) or leaves at exit (`Leaked instance:`, `Resource still in
  use:`), keep the game (`gds template test <t> --keep --suite <s>`) and run GdUnit's command line on its `game/`
  directly, with `--verbose` for the leak lines; for one case alone, add an `-i <suite>:<case>` for each other case
  ([the command line](#command-line)). **Watch out for:** `gds template test` prints one line a suite that passes and
  the last 30 lines of GdUnit's output for one that fails, `--godot-args=--verbose` included, so a suite's `print` lines
  and the leak list never reach you. **Seen:** gdstudio PR #1470 (the numbers) and PR #1501 (the leak lines),
  2026-11-14.
- **Approach:** Size a CI job's `timeout-minutes` from the measured seconds of its whole job on the slowest runner
  (import, every suite, setup), not a round number, and re-measure when the suite grows. **Watch out for:** the game
  template's 20-minute `godot` cap killed the first CI with the suite halfway through (186 of ~370 suites in 19.3 min,
  all PASSED; the full suite needs ~38-40 min on a 2-core runner), and a game that raised its cap twice as its suite
  grew (one run was cancelled at 45m18s) reads as a broken build, not a limit too small. **Seen:** gdstudio #1625,
  2026-12-24 (fix: the template's cap raised to 45 in #1625's step 1; oc-zombie #3 and #7, 2026-12-23, the game-side
  raises).

## Before the push {#before-the-push}

A change to a kit template is pushed only after the template's own proof has run, not just the kit's `pytest`:
`templates/<t>/game` has no GdUnit4, so its suites run with `gds template test <t>`, which makes a game from the
working tree in a throwaway workspace of its own, parses every script and runs the suites ([Proving a new
game](new-game.md#proof), gdstudio #830 and #917).

- **Approach:** Before pushing, run `gds merge-main`, then every folder of `game/tests` on the merged branch (or CI's
  own shard command), read the logs for `ERROR`, and ignore any earlier summary; before taking over a branch, list the
  processes whose command line names its worktree and stop the runner script first, then its `timeout` and Godot
  children, by PID. **Watch out for:** a hand-over said "tests passing" and was green only on the folders its author
  guessed: `tests/world` (light cap) and `tests/tuning` (sound tables) read the whole project and failed on a new light
  and sound field, and the old runner script kept moving to the next shard and overwrote the summary. **Seen:**
  Deadnight #1057, 2026-11-04 (fix: all folders on the merged branch, four loops at most, one log folder per run);
  gdstudio #901, 2026-11-10 (a test edited after the run).
- **Approach:** To see a new test fail first, save the diff (`git diff origin/main -- <paths> > file.patch`), run the
  revert, the test and the restore as separate commands with the test under its own `timeout` (or run it in a worktree
  of `main` with the new test copied in), and read `git status` after any killed command. **Watch out for:** revert,
  run and restore in one command: the timeout killed it between the first and the last and the worktree held main's
  files with the fix gone. **Seen:** Deadnight #987, 2026-11-04 (fix: the saved patch restored the work).
- **Approach:** When a change renames a method or changes its signature, search the tests for its callers (`git grep
  -n "<name>(" -- '*.gd'`) and run the full suite once, not only `--suite` on the files you changed. **Watch out
  for:** GDScript finds a wrong call only when the calling script loads, so the changed suites passed and the callers
  in other suites failed in the full run. **Seen:** gdstudio #901 part 2 (PR #997), 2026-11-10; PR #1427, 2026-11-13
  (a blend fix pushed with the full run still going: seven suites outside the changed files had passed on the snap).
- **Approach:** Read the run's exit code, not only its summary: free every node a suite keeps out of the tree (a pool's
  parked characters, a node removed with `remove_child`) inside the case, or keep it in the tree. **Watch out for:**
  GdUnit counts a node outside the tree as an orphan and exits 101 with every case green; CI pipes the run with
  `pipefail`, so the job fails; GdUnit counts a case's orphans before `after_test`, so freeing them there is too late.
  1710 cases passed and the exit was 101 from the spawner's parked pools in the net suites, which load the map ([the
  spawner](third-person/ai-characters.md#spawner): it now makes its pool on the approach). **Seen:** kit #969,
  2026-11-11; PR #1233, 11-11 (`after_test` too late); PR #1248, 11-11 (a member `Late.new()` added in `_ready`:
  freed at `NOTIFICATION_PREDELETE`); PR #1422, 11-14 (rig in `before_test`, join in the case: 1548).
- **Approach:** Judge a `leaked at exit` line against `main` only from a full run of both; a run of a few `--suite`s
  that ends with one is run on `main` with the same suites before it counts against the change. **Watch out for:** a
  subset run can end with "leaked at exit" on `main` too (which scripts load, and in what order, depends on what ran:
  [the folder scan](test-exit-leaks.md#folder-scan)), so a subset's leak is not the branch's until `main` is clean on
  the same run. **Seen:** gdstudio PR #1233 (AI section), 2026-11-11.

## Change nothing a run reads {#inputs-of-a-run}

- **Approach:** Commit first, then start the long suites, soaks and measuring arms, and change nothing they read while
  they run (a generator's output, baked meshes, the tests, a merge of main); to go on working, run them in a detached
  worktree of the commit (`git worktree add --detach <dir> <sha>`, one `--import`). **Watch out for:** suites read the
  scene and baked meshes as each suite starts, so a run begun on one scene finished on another ("the way ends 8.6 m from
  the hall"); `gds merge-main` during a soak brought a new `class_name` and every later chunk failed to compile; a
  "before" arm started after the edit measured the new code. **Seen:** Deadnight #994, #917, 2026-11-04; Deadnight #764,
  2026-11-03; Deadnight, 2026-11-03 (soak) (fix: the runs were stopped by PID and rerun on the commit).
- **Approach:** To compare two trees, name both behaviours in the run's arguments (`--ray=body`, `--ray=walls`) so the
  code under test no longer decides what is measured, add a control that must come out equal in both arms (a place the
  change cannot reach), run each arm once by hand and see its success line before looping, and print the first error
  line of every dead run. **Watch out for:** one probe run against both trees called a function the old tree lacked and
  a loop that counts "no done line" as a death read "died 30 of 30" before the change as a perfect-looking result (the
  real before rates were 2, 3 and 0 of 100). **Seen:** Deadnight #764, 2026-11-03; Deadnight, 2026-11-04 (cold loop)
  (fix: a separate probe for the old tree; the lot, where the ray is never asked, matched in both arms).

## A gate on time on a shared runner {#timing-gates}

<!-- new section: the page said how to run the suites, not how a suite that judges a timing reads GitHub's shared
     runners, which turned main red on unchanged code (gdstudio #1405) -->

A suite that judges a time runs on GitHub's hosted runners, a pool of several processor models shared with other
jobs, and on a desktop other agents load. Read its number as the runner's as much as the code's:

- **Counts tight, time loose.** Hold what does not move with the machine exactly (paths asked, thinks, rays, nodes,
  bodies stepped) and a time only as a ratio of a ruler timed in the same seconds, with a limit wide enough for every
  runner ([the budgets](performance-budgets.md#budgets-counts-tight-time-loose)).
- **Choose the ruler from CI, not from the desktop.** Print every candidate ruler beside the timing, run the suite 50
  times on the runners (a matrix of shards with `lscpu` printed, as `.github/workflows/ai-cost-gate.yml` does) and
  keep the ruler whose ratio spreads least from the fastest run to the slowest. Expect a spread left over: the same
  runner reads the same code 1.3 times apart from one process to the next while every ruler holds still.
- **A table for each system.** Linux and Windows build the same code to different speeds (the C library's `sin`, the
  physics), so a ratio that is right on the desktop is wrong on the runner. Key the limits by `OS.get_name()`.
- **Put the limit between the highest ratio seen and twice the lowest**, and prove it in the suite: a case that makes
  the timed work cost twice itself (spin on the clock as long again after it) and expects the gate to fail, so the
  gate's teeth run wherever the gate runs.

- **Approach:** For a timing gate that fails on CI with nothing near it changed, collect its printed rows from 100 or
  more CI runs (`gh api --allow-escape-sequences repos/<repo>/actions/jobs/<id>/logs`, then grep the rows; without the
  flag `gh` refuses a log with colour codes and writes nothing), compare each candidate divisor's spread, and soak the
  change 50 times before trusting it. **Watch out for:** the AI cost gate's ruler (a GDScript loop) was chosen on the
  desktop and followed the step on the runners at a slope of 0.6, so the step ratio read 3.9 to 8.1 and failed main at
  8.06 against 8.0; a physics ruler spread 1.55 times over 150 runs where the GDScript one spread 1.73. **Seen:**
  gdstudio #1405, 2026-11-13 (fix: `PhysicsRuler`, limits by system, the teeth case `SlowAiDirector`); before it,
  8.52 and 8.349 on #1364 and #1399, 11-12.
- **Approach:** Measure a timing gate in fresh processes of its own (a bench scene the suite starts headless with
  `OS.execute`), judge the median of a few, and pool the sizes into one score over each size's typical ratio, with a
  looser limit on one size; set both from a soak of those processes, the limit about as far over the highest score as
  under the twice-as-slow case's lowest. **Watch out for:** limits set from a soak of the suite alone failed twice a
  day in the template job, which runs it after other suites in one process: there the AI's counters and heap differ
  and the same code read 1.6 to 1.8 times apart, against 1.4 fresh. **Seen:** gdstudio #1526, 2026-11-14 (fix:
  `AiCostBench`, three processes, score limit 1.48; 150 soak runs read 0.88 to 1.26, twice as slow 1.76 to 2.54).
- **Approach:** When collecting a gate's rows from many CI runs, fetch only the job that prints them and wait on a run
  with one background `gh run watch --interval 60`; put everything the change needs (the shard time table too) in
  before the pull request's soak starts. **Watch out for:** 270 runs' job lists and logs beside three `gh run watch`
  at the default 3 s used the account's hourly API budget, and every agent's `gh` call failed for ten minutes; a push
  after the soak passed started all 50 runs again. **Seen:** gdstudio #1526, 2026-11-14.
- **Approach:** When one timing gate is found reading the runner, list every other gate on time in the suites (`grep
  -rln "calibration\|ruler" tests/`) and treat each the same way in the same week; print the processor beside each
  row and read the spread model by model. **Watch out for:** the walking crowd's frame budget, set on the desktop,
  read 2.40 against 1.70 on CI the day the AI gate was fixed; one processor model's runs agreed within a few percent
  while the models stood 1.5 times apart over every ruler tried, so the limit, not the ruler, was wrong; in the full
  template run the gate read 5 to 17 % over the same gate run alone. **Seen:** gdstudio #1451, 2026-11-13 (limits
  2.2 Linux, 2.4 Windows, the best of three windows, a twice-as-slow case).
- **Approach:** Print the process id (`OS.get_process_id()`) in every row a bench or a timing gate prints, so a soak's
  rows group by process and one runner's processes compare with each other, apart from the spread between runners.
  **Watch out for:** the same runner reads the same code 1.3 times apart from one process to the next; rows with no
  process id cannot tell that spread from a candidate ruler's, and pooling them hides which one moved. **Seen:**
  gdstudio #1534 (PR #1538), 2026-11-14 (`ai_cost_bench.gd` keeps a `pid` field; no candidate ruler beat the physics
  ruler over 100 runs).
- **Approach:** When a gate judges a real-time-derived quantity (the AI director's microsecond budgets), resample it on
  a trip: re-run in fresh headless processes up to a bound, pass on the first green sample, and fail at once on
  everything else; keep the fault-injection teeth, so a real regression trips every sample. **Watch out for:** the AI
  keeps counters across a process, so a replay is a fresh start with the same seed, and the real-time budgets make a
  variable 2-core runner diverge from the locally pinned interleaving: a single-run `stuck_share` gate measured runner
  noise (1.05 % at t=120, then 14.19 % at t=20) while the suite was green in isolation 3/3 with six agents running the
  project in parallel. **Seen:** oc-zombie #13 and #19, 2026-12-23 (fix: the bounded resample with first-green
  selection; the selection logic unit-tested, the fault-injection suite run single).

## Running more than one {#parallel}

- **Approach:** Before filing a flake, reproduce it with nothing else of the same project running and ask whether the
  failing test touches a path, port or temp file another run shares; name test files by process id
  (`QuietSettings.test_path`), give servers port 0, and run one net shard at a time, its log in a file. **Watch out
  for:** every run of a project shares `user://`, and a suite's setup and cleanup delete its fixed file name: one run
  removed it between another run's write and read (3 of 6 concurrent pairs failed, alone never) and a flake issue was
  filed; two parallel full-shard runs of net suites with fixed ports
  printed nothing for 25 minutes (alone: 8). **Seen:** Deadnight #594, 2026-11-02; Deadnight #1231, 2026-11-05 (fix:
  6 of 6 concurrent pairs passed).

- **Approach:** Name every file a suite writes under `user://` by process id (the 3D Third Person template's
  `TempUserFile.path` in `tests/fixtures/`) and delete it in `before_test` and `after_test`. **Watch out for:** every
  game `gds template test` makes has the same name and so the same `user://`, so a fixed name is never harmless on a
  machine many agents share. **Seen:** gdstudio #1043, 2026-11-10 (two settings suites with fixed names: 8 of 10
  concurrent rounds of two copies had a failing run; with `TempUserFile`, 20 of 20 runs passed).

## State a test inherits {#state-a-test-inherits}

<!-- new section: the page covers how a run is started and read; nothing covered what a test inherits from the
     suites before it -->
- **Approach:** Reset every per-test member in `before_test` (`_backdrop = null`); "not set" must never mean "not set
  by an earlier test". **Watch out for:** a suite is one object for all its tests: an `auto_free` node an earlier test
  stored in a member was freed after it, and a later test that skipped the backdrop passed the stale reference on
  ("previously freed" in `setup`) while the tests that built it first passed. **Seen:** Deadnight, 2026-11-03 (fix:
  the reset in `before_test`).

- **Approach:** To settle a failure or hang that depends on suite order, run a throwaway suite (never committed)
  between each two suites of the real shard order (`tools/ci_test_shards.py --shard N`) that appends what changed
  since the last one: the public `static var` lines of every global class (from `script.source_code`, then
  `script.get(name)`), `Engine.time_scale`, `paused`, mouse and window mode, the root's children and held actions.
  **Watch out for:** GdUnit runs a shard in one process, so every static, held action and node under the root is
  inherited by the next suite, and "the pair passes" proves only that the pair is clean; reading suites for leaks
  found one by luck. **Seen:** Deadnight, 2026-11-05 (fix: nine shards, about 150 entries each, named every leaker by
  position).

- **Approach:** A test that reads node names reads only the names someone chose: skip names that start with `@` (the
  engine's `@<Class>@<counter>`), and make a real engine name by adding an unnamed child, since setting `node.name =
  "@..."` by hand does not keep the `@`. **Watch out for:** the counter counts every node the process made before, so
  a short word or a number in a word list will one day meet it: a check for words from another game's setting failed
  on `@MeshInstance3D@31945` ("1945") only when earlier suites left the counter passing it. **Seen:** Deadnight #878,
  #896, 2026-11-03 (fix: the check skips engine names and still reads every authored name and `Label3D` text).
