# examine

The examiner records with the `nwdes examine` CLI verbs and closes. See [role recording](index.md#role-recording).

The examiner records its observations, then sets a verdict for every current E ID: met; unmet with class oracle_gap, product_violation, expectation_defect, observation_gap, or unstable; or not_examined with a reason. Each met or unmet verdict cites at least one recorded observation; a not_examined verdict carries its reason instead. The close outcome follows the verdicts. An unmet row of class oracle_gap, product_violation, expectation_defect or unstable rejects the examination. An unmet row of class observation_gap means the capture cannot show the behaviour: a limit of the probe, not a product failure. It makes the examination indeterminate, unless the owner has waived that row: a waived capture gap is neither met nor unmet and contributes nothing, and the next examination records it with its waiver (see [expectations](expectations.md#waiving-a-capture-gap)). A waiver on any other verdict is inert and the close says so. A not_examined row is also indeterminate. Only an all-met or all-waived set is accepted. Closing stores the cited text with the verdicts and renders the acceptance brief. nwdes does not judge the evidence.

The lean route invokes the examiner after whole-candidate review, without host observations or root context. Pass its complete bundle inline. The examiner gathers its own observations in the named public-only workspace, records each through its generated examination recording verbs before citing it, and judges from the user's point of view. Source, diffs, private plans and producer judgments do not belong in its packet. There is no per-slice charter step and the root submits no reply file.

A record can contain unmet expectations; a successful close alone is not a successful public examination. Resolve unmet expectations before integrating the same reviewed candidate. Each finding a rework repairs becomes an oracle test, observed RED and then GREEN, as the rework bundles state.

## Gathering public evidence

The bundle's TASK section sets the probing rules. The examine level limits only how many examinations the delivery admits.

Run these verbs from the candidate checkout top level, using the workspace named in the bundle:

```sh
nwdes examine read --workspace W
nwdes examine read --workspace W docs/guides
nwdes examine probe --workspace W -- nwdes --help
```

`read` lists a directory or prints a regular file relative to `W/public`. It refuses paths outside that projection or through a symlink with `ReadRefused`, exit 2.

`probe` admits only the public commands its candidate declares. A committed `.nwave/examine.json` decides whenever it is committed. A committed `pyproject.toml` with `[project.scripts]` does not decide alone when that declaration is committed: when both name the same console commands, the declaration's built executables run; when the names differ, the prompt is refused with `InputUnreadable` naming both files and nothing is examined. A `pyproject.toml` without console scripts leaves the commands to the declaration. Without any committed declaration, a `pyproject.toml` with `[project.scripts]` decides, as it always has: an admitted Python command runs through the current Python interpreter with `-I -B`, no shell or project runner, and candidate import roots derived from the committed wheel package declarations. The declaration is described in [Declaring public commands](#declaring-public-commands). A declared command runs its built file directly, with no interpreter and no toolchain. Arguments and `--option=value` values must be relative and resolve inside W from `W/scratch`; escapes, including symlink escapes, produce `ProbeRefused`, exit 2, naming the admitted commands.

The declared file is a build output, not a committed file: it must be a regular file with its executable bit. The check follows no symlink and opens each name of the path relative to the directory before it. Where the descriptor start works, the probe starts the very file it checked, through its descriptor, so a later replacement of the path cannot change what runs on that route. Only a refusal of the descriptor start for permission changes the route, to the verified path start in the next paragraph, which has its own limit. Each cause has its own refusal, all `InputUnreadable` naming the path, and each refusal names its own remedy: a symlinked file (remove the symlink, then build), a symlinked directory on the path (remove that symlink, then build), a path component that is a regular file (remove it, then build), a directory the user cannot search (give search permission), a missing file (run the build the declaration names, so that the path becomes a regular file), a file without its executable bit (`chmod +x PATH`), and a name the file system cannot hold (shorten it). A launch the system refuses is named by its cause. After a refused descriptor start, the path start is tried; a refusal of that start is named by its cause: a file system mounted noexec (`EACCES` or `EPERM`), a file that is not a program (`ENOEXEC`), and any other error, which the examiner names as having nothing to run. A file the system cannot start is refused by the same name.
Where the system refuses the descriptor start for permission (`EACCES` or `EPERM`, as macOS does for a start through `/dev/fd/N`), the probe verifies the same file again and starts it by its path. The second verification opens the declared path with the same no-symlink walk and compares device, inode, size and modification time with the file it verified before the descriptor start. A link at the path is refused with the symlink cause; a file whose identity differs is refused with `InputUnreadable` naming the path and the cause `changed after its descriptor launch was refused`. A path start is never made without that verification. The outcome line on stderr names the path and says `launched by path`, before the program's own output. Where the descriptor start works, it is the only start, as before. Unproven limit: the system resolves the declared path when it starts the file, so a replacement in the window between the second verification and that start is not excluded by this check. The Quint model `models/examine_relaunch.qnt` reaches that window (its `identityKept` property is violated by a replacement there); the claim the model checks is that a path start follows a successful verification.

Protection depends on the platform. Where the descriptor start works, the examiner never checks a path by name and then runs it by name: it opens each name of the declared path relative to a directory descriptor without following symbolic links, then runs the very file it opened through that descriptor. Only a refusal of the descriptor start for permission leads to the verified path start described above. Where the platform cannot open names this way and is not Windows (any platform without descriptor-relative no-follow opens), every declared executable is refused with `InputUnreadable` naming the path, cause `no_descriptor_walk`, and a remedy: examine the candidate on a platform that has them. The declared path is used exactly as written; no suffix such as `.exe` is added.

On Windows the descriptor walk does not exist, so the examiner uses a weaker check, stated here so that it is not mistaken for the Linux and macOS guarantee. Each name of the declared path is checked for a reparse point (a symbolic link, junction or mount point); a reparse point on any name is refused with `InputUnreadable` naming the path, cause `reparse_point`, and a remedy. The declared name must be a regular file whose name ends in `.exe` (Windows has no execute bit, so the suffix decides). The examiner holds the declared file open for the run and compares its identity (device, file index, size and modification time) with the held handle just before the start, then starts the program by its path. The file is checked before the start and not pinned at the start: each name on the path is checked for a reparse point at the check and again just before the start, and the file's identity is compared just before the start. Not closed: the window between that last comparison and the process creation. The examiner sets no share mode of its own.

What a real Windows run observed (`windows-latest`, runner image `20261103.629`, the probe workflow `.github/workflows/windows-probe.yml`; the facts are in the log of probe run 6, branch `probe/windows-5`, which reports 24 passed): a real junction and a real symbolic link on the declared path were refused (`test_a_real_junction_on_the_declared_path_is_refused_with_the_reparse_explanation`, `test_a_real_symbolic_link_on_the_declared_path_is_refused_with_the_reparse_explanation`); a real `.exe` was admitted and started, and its probe output equalled a direct run of the same program (`test_a_windows_declared_executable_reaches_the_examine_prompt_and_runs`); a `.bat` was refused with the suffix remedy, and the remedy led to an accepted prompt (`test_a_declared_bat_is_refused_with_the_suffix_explanation_until_it_is_renamed_to_exe`); the holding process's rename and delete of the held file were refused by Windows with `PermissionError`, winerror 32, and an open for writing by that process was allowed (the log lines `share-mode observation: rename: PermissionError winerror=32`, `share-mode observation: delete: PermissionError winerror=32` and `share-mode observation: open-for-write: allowed` come from `test_the_share_mode_of_the_held_file_is_observed`, which prints these results and asserts none of them). Not observed: other Windows versions, other file systems, antivirus software, long paths, a directory on the path being renamed, and another process opening or writing the held file. The probe prints the guarantee at every run, and the examine prompt carries it on Windows. Run id: the card request cites GitHub run `43905833277` for these results; the host reports that run as a successful `workflow_dispatch` run on `master` (headSha `7d3fe87eb`). No log in the workspace carries that run id, so the facts above are attributed to probe run 6 (branch `probe/windows-5`) and not to run `43905833277`; whether the two are the same run is not verified.

Owner questions, still open; this text does not decide them. Whether an explicit share mode should be set on the held file (DEC9 of the t-0453 decisions record; the observation above used the examiner's own open, with no share flags, so it shows that open's behaviour and not an explicit mode). Whether option B, which holds the file, compares its identity and starts it by path, should be replaced (DEC1; Jev was consulted and its answer is informing only). Whether `.bat`, `.cmd` and `.com` files should ever be admitted (DEC11, the `.exe`-only rule; the observed `.bat` refusal does not decide it). Whether the decision of 16 November 2026 supersedes the old rule D10 for Windows only (S9).

On Windows a declared name that is a regular file but does not end in `.exe` is refused with `InputUnreadable` naming the path, cause `windows_not_program`, and a remedy: rename the file, or build it, so that its name ends in `.exe`; change the `path` field of that command in `.nwave/examine.json` to the new name; commit that file; then rebuild the examine prompt. The chmod remedy of the POSIX refusal is not offered there, because it cannot lead to an acceptance on Windows. Whether `.bat`, `.cmd` and `.com` files should be accepted is an owner question (DEC11 of the decisions record).

Accepted limits, decided by the owner: the descriptor pins the file's inode. It is not a sandbox, it does not protect bytes rewritten in place before the start, and it does not constrain what the declared program does once it runs. Python byte identity rests on the characterisation tests and the unchanged code path, not on every possible input. An execute-only native executable (mode `0111`) is accepted and run where the platform provides `O_PATH` (Linux). Without `O_PATH` (for example macOS) the descriptor open needs read permission on each directory and on the file, so such a file or directory is refused with `not_readable` and a remedy that grants read permission. An execute-only script is not run: its interpreter must read it, as a shell would refuse it. The Windows branch is tested on Linux with the platform facts injected, and it also ran on a real Windows runner in the probe workflow; the observations of that runner and their limits are stated in the Windows paragraph above.

A candidate with no readable declaration is refused with `InputUnreadable` naming the declaration file. The workspace shows the default prose under the documentation roots (`docs/guides`, `nWave/skills`, `nWave/templates` and `nWave/agents`, `.md` and `.tmpl` files), as for every candidate, and the prose a committed `.nwave/config.json` declares under `examine.public`, described in [Declaring public prose](#declaring-public-prose). Source files are not shown, but prose placed under those roots, or matched by a declared pattern, is, by design. Missing third-party imports remain the command's public failure. Its cwd, HOME and TMPDIR are scratch; only PATH and LANG are copied from the invoking process, with LANG defaulting to C.UTF-8. The command's exit and both byte streams pass through, replacing every candidate checkout path with `<candidate>`.

Every read and probe rechecks the committed public projection, refusing `WorkspaceContaminated` when names or bytes differ, a public entry is writable, or the workspace is inside either checkout. Top level must contain exactly real `public` and `scratch` directories. The public projection admits no symlink; scratch may hold arbitrary examiner entries, including symlinks, and workspace inspection never follows them. Probe argument resolution still refuses escapes through scratch symlinks. Projection reads use the optional git port with ambient GIT_* variables removed; unavailable git yields `InputUnreadable`, exit 1. The workspace and bundle contain no checkout location. These boundaries do not confine the examiner's own Bash process or paths an admitted program computes internally.

## Declaring public prose

A committed `.nwave/config.json` may declare, under `examine.public`, the paths and globs of public prose beyond the defaults:

```json
{"examine": {"public": ["docs/runbooks/**.md", "README.md"]}}
```

- Each entry is a path or glob relative to the candidate. `*` matches within one path segment, `**` matches across segments, and `/**/` matches zero or more directories. Only the committed blob is read, never the working tree.
- The declared set extends the defaults: a declaration never removes a default path. The prose-only classification of a handoff keeps the defaults alone.
- The declaration is refused with `InputUnreadable` naming `examine.public`, exit 1, when the configuration is not valid JSON or not a JSON object, the `examine` key is not an object, `examine` holds a key other than `public` or `level` (the examine level, which the level reader owns and this reader ignores), `examine.public` is present but not a non-empty JSON array, or an entry is not a string, is absolute, or has an empty, `.` or `..` segment. A configuration without an `examine` key, or with an `examine` object that has no `public`, declares no prose beyond the defaults.

Two refusals protect the public set, both before any workspace exists, so neither counts an examination round. Each is run by a test in `tests/nwdes/acceptance/test_examine_public_set_refusals.py`.

- `InputUnreadable: examine.public in .nwave/config.json is not committed`, exit 1: the working tree declares `examine.public` and HEAD's configuration does not (HEAD has no configuration file, or its configuration has no `examine.public`). The examiner reads committed files only, so the declaration would be ignored. Commit the file, then rebuild the examine prompt. A working tree whose `examine.public` differs from HEAD's when HEAD also declares it is not refused: HEAD's declaration decides, as before. A working-tree configuration that cannot be parsed counts as declaring nothing here; the readers of the project tier report its defect.
- `InputUnreadable: no public file at HEAD for the examiner`, exit 1: the public projection holds no file, because HEAD commits nothing under the default roots and nothing a declared `examine.public` matches. Commit a Markdown file under one of the default roots, or declare the files the examiner may read. When the first refusal also applies, only it is printed: the second cannot be judged until the declaration is committed.

Each example is run by a test in `tests/nwdes/acceptance/test_examine_public_prose_declaration.py`.

## Declaring public commands

The declaration is `.nwave/examine.json` in the committed tree; only the committed blob is read, never the working tree. It is one JSON object with a `commands` list, an optional `suites` list (see [Declaring suites](#declaring-suites)) and an optional `build` text; it holds `commands` or `suites`:

```json
{"commands": [{"name": "greet", "path": "bin/greet"}], "build": "run the build that writes bin/greet"}
```

- `commands`: each entry has the keys `name` and `path`, and optionally `timeout` (see Declaring suites). A name matches `[A-Za-z0-9][A-Za-z0-9_-]*` and is unique. A path is relative to the candidate and names the executable the build already wrote there. The path rule follows the host. On every host a path is refused when it is empty; when it is not valid UTF-8 text (an unpaired surrogate); when it starts with `/`, which makes it absolute; when it contains a NUL or other control character; or when a segment split on `/` is empty, `.` or `..`. On Windows a path is also refused when it starts with `\` (UNC or device), when it starts with a drive letter and a colon such as `C:`, and when a segment split on `\` is empty, `.` or `..`. Every other in-root file name is admitted and runs. On POSIX that includes a backslash inside a name (`bin/a\b`, `\tool`, `bin/a\..\b`), a colon inside a name (`bin/a:b`) and a name that starts like a drive (`C:tool`). The `chmod` command the examiner prints for a file without its execute bit is `chmod +x -- ` followed by the path shell-quoted, so it runs exactly as printed for every admitted path.
- `build`: optional text shown only in refusal remedies. The examiner never runs it.

Unknown keys, duplicate keys and a document that is not a JSON object are refused with `InputUnreadable` naming the first violation. Each example below is run by a test in `tests/nwdes/acceptance/test_examine_declared_executables.py`.

The declaration is committed, so it must not be ignored. nWave's generated `.nwave/.gitignore` re-includes `config.json` and `examine.json`: `nwave-ai project enable` writes that body on a fresh generation and regenerates a file written by an earlier release, as the tests `test_project_enable_keeps_the_examine_declaration_trackable_on_first_and_repeated_generation` and `test_the_nested_gitignore_keeps_the_examine_declaration_trackable` check. A project whose `.nwave/.gitignore` was written by a release without this re-include (for example 4.4.0) must run `nwave-ai project enable` again, or add `!examine.json` to that file by hand, before the declaration can be committed. A root `.gitignore` that ignores `.nwave/*` must also re-include `!.nwave/examine.json`; nWave does not rewrite the root `.gitignore` for it.

## Declaring suites

A suite is a command the project already runs to check its own product from the user's side, for example its end-to-end command. It is declared beside the commands, in the same committed file, and runs through `nwdes examine suite`. The examiner judges its outcome against the fixed expectations and reads no source.

```json
{"suites": [{"name": "e2e", "argv": ["bun", "run", "test:e2e"], "forward": ["DATABASE_URL", "PAYMENT_TOKEN"], "approval": "moves real funds on the staging payment provider", "timeout": 900}]}
```

- `name` and `argv` are required. A name follows the rule of command names, and commands and suites share one set of names: a name is used once. `argv` is a non-empty list of text words and no word holds a NUL. No shell reads it: each word reaches the program as written, so a word that holds `;` is an argument, not a second command. The first word is either a bare program name, searched on the `PATH` of the process that runs the verb, or a file of the candidate named by a path relative to the repository root (it follows the path rule of command paths above, so it is never absolute and never holds `.` or `..`). A script at the root itself is started as `["sh", "e2e.sh"]`.
- `forward` (optional): the names of variables to take from the environment of the caller, as `[A-Za-z_][A-Za-z0-9_]*`, each once. Values are never stored in the declaration, a record, a refusal or a prompt; only the names are. A variable counts as present when it is set, even to the empty text.
- `approval` (optional): a non-empty text saying why a person must approve the suite, for example that it moves real funds. A suite with an approval text does not run until the host records the person's word (see "Stop and ask").
- `timeout` (optional): whole seconds from 1 to 7200. A suite defaults to 1800 seconds; a command (see above) takes the same optional key and defaults to 60 seconds. A boolean, a fraction, a text or a number outside the range is refused.
- `commands` may be empty or absent when `suites` is declared. The file must hold `commands` or `suites`. `{"commands": []}` is the project's statement that it has nothing runnable; the file that is absent is still refused with `no examination declaration at HEAD`, because that is a project that has not said anything.

The declaration is read only from the committed blob, as before. A bad suite is refused as the other declaration problems are, with `InputUnreadable` naming the file, the suite and the field, before any workspace exists; it counts no examination round. Every refusal's remedy is the committed fix, and the tests commit it and run the prompt again.

### Running a suite

`nwdes examine suite --workspace W NAME` runs the suite from the repository root (the checkout the prompt was built in; the working tree, not HEAD, as for declared commands). Its environment holds `PATH` and `LANG` from the caller (`LANG` defaults to `C.UTF-8`), `HOME` and `TMPDIR` set to the scratch folder of the workspace, and each forwarded variable that is set; nothing else of the caller's environment reaches it. A suite that needs the real `HOME` forwards `HOME`. Its standard input is the null device.

The output is printed with the candidate path masked, and kept as evidence in the workspace: `scratch/suite-output/NAME.stdout`, `NAME.stderr` and `NAME.status` (`exit N`, or that it ended at its timeout), replaced by each run. The exit status of the suite is the exit status of the verb: a failing suite is evidence, not a refusal. Every non-empty forwarded value, however short, is replaced in one pass, longest first, by a mask that contains none of the forwarded values (`<forwarded>`, or the next candidate when a value is part of it), in the printed and the kept output, so a suite that prints its own configuration does not leak it. A value is compared as the bytes the environment holds (the platform encoding with surrogateescape), so a value made of bytes that are not text is masked too. The result is checked again against every value, because the text on both sides of a mask can join into one; a stream in which a value could still be read is suppressed whole and prints nothing. The cost is that a short value such as `1` also replaces ordinary text of the output where it occurs. Not covered, because the masking is textual: a value the suite prints encoded (base64, hex) or split across writes, a value in an encoding other than the platform's, and a case variant. The tests draw values from any Unicode text, from surrogate-escaped bytes and from the mask's own words, and are evidence, not a proof.

A suite that does not exit within its timeout is ended with its process group and every descendant still linked to it by parent (its own session on POSIX; the group and each descendant found are first stopped with SIGSTOP, re-reading the process table until no new one appears, so that none can start another while the tree is read, and then each is killed by its pid, never by name; the table is read from `/proc` where it exists and from `ps -A -o pid=,ppid=` elsewhere, such as macOS, where only the parser is tested here; `taskkill /F /T` on Windows, with a time limit and its failure ignored). A child that left the group (`setsid`) is ended; a daemon that was re-parented to init before the timeout is not found, a process that forks between two reads of the table can still escape (the rounds are bounded), and nothing portable closes either without a control group or a job object. The guarantee is therefore the tree as it is linked by parent at the timeout, not every process the suite ever started; narrowing the request to that is the owner's decision. The Windows branch was not run, its output so far is kept, and the verb refuses with `SuiteTimedOut`, naming the suite and the timeout and saying that a server must be started by the suite itself. No server is started in the background and none is stopped later: the project's own end-to-end test starts and stops its servers. `nwdes examine probe` ends a declared command at its timeout the same way and refuses with `ProbeTimedOut`; it ends only the command's own process, because the probe's start is the one the descriptor-launch tests act on.

### Stop and ask

A suite needs two things that the examiner cannot supply: the person's approval when it declares one, and each forwarded variable. When either is missing, `nwdes examine suite` starts nothing and refuses with every need in one pass: `SuiteNeedsApproval` names the suite and its approval text; `SuiteVariablesMissing` names the suite and the variable NAMES. The HOW tells the examiner to stop and ask the person through the host, never to record `not_examined`, never to approve or set anything itself, and to run the same verb again afterwards. The stop writes nothing: no examination record exists after it, so no examination round is counted (a round is counted when an examination closes), and the examiner records no verdict for it.

The person's word reaches the tool through the host. The host runs `nwdes examine approve --workspace W --suite NAME --by 'WHO: the reason'`, which needs a terminal and keeps the words with the digest of the suite's whole definition (name, argv, forwarded names, approval text, timeout) in the record of that workspace. Consequences: an approval holds for that workspace only, so a repaired candidate in a new workspace asks again; and a suite whose declaration changed after the approval asks again. The suite verb has no option that carries an approval, and `nwdes examine approve` is not listed in the examiner's prompt. The approve verb refuses (`SuiteApprovalRefused`, exit 2) unless the process was started from a terminal, so a process with pipes, such as the shell of an agent, cannot record an approval; the stop text does not print the command. This is a barrier against an examiner that runs commands without a terminal. It is not a sandbox: a process that can open a pseudo-terminal of its own, or read what the person types, is not stopped, and the tool cannot know who is at the keyboard. The tests show the refusal with pipes and the acceptance with a pseudo-terminal.

### Setup check

The prompt checks the setup before it builds the workspace, so a failure is a host setup error that counts no round. For each suite it looks for the first word of the argv and starts nothing: a bare program name must be found on `PATH`; a path must name a regular file of the candidate, whose real path after every link lies inside the repository (a link that leaves it is refused with its own cause), and that has its execute bit (the check is skipped where the system has none, on Windows). All failures are reported together as `InputUnreadable`, each with what, why and how. The check never runs a suite, and never one that needs approval. The declared commands keep the checks above (a regular, executable, unlinked file). A launcher that finds the repository by a relative path cannot be detected from outside; its working directory is stated instead, in the prompt and here: a probe runs a command with the workspace scratch folder as its working directory, outside the repository, and starts the file through its descriptor where the system allows, so a launcher that locates the repository from its own path fails there. A suite runs from the repository root, which is where such a project's own end-to-end command expects to run.

### What the examiner is told

The workspace section of the examiner's prompt states what the project can run. With suites, it lists each suite (its name, its verb, its timeout, the approval text and the variable names), tells the examiner to use them as user-level evidence, never to ask the host for a parallel harness (a stand-in provider, a served page, a clock control) while a suite exists, at most to name the expectations the suites do not cover, and to stop and ask when a suite stops. With declared commands it keeps the probe line and adds where a probe runs. With neither, it says that no runnable setup exists, so the examiner does not find out by failing.

## Verification status of the declarations

The acceptance tests named here run on Linux, and the probe's launch faults are simulated: the tests inject the `EACCES` refusal of a descriptor start at the operating-system start port, because the real refusal depends on the platform. Test `test_a_fresh_workspace_under_a_symlinked_temporary_directory_is_built` reproduces the macOS `/var` link with a symbolic link on any system. On a real `macos-latest` runner the six new test files were run by the probe workflow `.github/workflows/macos-probe.yml`. The run of the base tree with the new tests (GitHub run 43292846214, branch `probe/examine-red`) gave 18 failed and 0 passed: the workspace under the macOS temporary link was refused with `WorkspaceContaminated`, and the descriptor start was refused with `Permission denied`, the real refusal that the simulation stands for. The run of the candidate (GitHub run 43292846244, branch `probe/examine-green`) gave 18 passed. These two runs prove the macOS behaviour of those six files. The green run does not observe the real descriptor refusal on the candidate: the suite still injects it, so the path start on macOS is proven only through the simulated refusal. The modified suite `test_examine_declared_executables.py` is not in the workflow, because it holds platform-conditional cases and the simulated descriptor tests, and the probe runs only the new tests. The Windows branch is covered by `tests/nwdes/acceptance/test_examine_windows_executable.py` and `tests/nwdes/unit/test_windows_declared_status.py`, which inject the Windows facts on Linux, and by `tests/nwdes/acceptance/test_examine_windows_real_system.py`, which runs only on a real Windows runner in the probe workflow `.github/workflows/windows-probe.yml`; the observations of those runs are in the Windows paragraph above.


### Rust

The build is `cargo build --release`; the declaration names the release binary. A test runs that build for real and skips where `cargo` is absent.

```json
{"commands": [{"name": "greet", "path": "target/release/greet"}], "build": "cargo build --release"}
```

### Go

The build is `go build`; the declaration names the binary it writes. The examiner does not run `go build`. The test runs the declared file through the same contract with a shell launcher standing in for the build output, so the `go` toolchain is not exercised by that test.

```json
{"commands": [{"name": "serve", "path": "bin/serve"}], "build": "go build -o bin/serve ."}
```

### Shell launcher

The declared file is a shell script with its executable bit, written or copied into the built location. Two commands, each with its own file, run under their own public names.

```json
{"commands": [{"name": "greet", "path": "bin/greet"}, {"name": "serve", "path": "bin/serve"}]}
```

## Workspace removal

nwdes removes the examination workspace after `nwdes examine close` succeeds: every workspace its prompts recorded in this checkout, each named in the close output. A refused close removes nothing and keeps the workspace for the retry; a workspace whose top level is not exactly `public` and `scratch`, or that differs from the committed projection, is kept and named as kept. A close run from a worktree other than the one that built the prompt removes nothing and says so. The examiner deletes only the files and directories it created outside its workspace for this examination, and nothing else. It never deletes the candidate checkout, nwdes records or any path it did not create, and it names in its final message any trace it could not remove. Evidence remains in the recorded observations and verdicts.

## Scratch and fixtures

Fixtures go in the bounded scratch under the examination workspace. Avoid RAM-backed file systems for large scratch.

## Recording and citing observations

Use the scope flags from the generated verb reference on each recording command:

```sh
nwdes examine observation add --feature greeting --text "The public greeting names the visitor."
nwdes examine verdict set --feature greeting --expectation E1 --verdict met --observation O1
nwdes examine close --feature greeting --outcome accepted --diagnostic "Every expectation is judged from public observations."
```

`observation add` prints its nwdes-issued O ID; use that printed ID, not an invented identifier. `--observation` is repeatable, so a verdict can cite several observations and several verdicts can cite the same observation. `--text-file PATH` reads literal UTF-8 instead of inline `--text`. Observation text, including empty file contents, CRLF, trailing newlines and backticks, is preserved exactly in the published facts and fenced acceptance text.

`observation set --id O1 --text TEXT` replaces the text without changing its ID; `--at N` selects the same row by its 1-based position. `observation remove` accepts either selector and leaves any citations in place: close refuses a dangling citation rather than silently changing the judgment. Removed IDs are not reused within the draft.

A verdict without a citation is refused with `UncitedVerdict`. Close checks every current E ID together and refuses missing verdicts with `PartInvalid` or citations to unrecorded observations with `DanglingReference`. Refusals retain the draft and name the record-and-cite remedy; nothing is published until the whole examination is valid.

`close` always takes `--outcome accepted`. nwdes publishes the outcome the verdicts derive, by the class rules at the top of this page, and prints it as the last line of the close output. Any other `--outcome` is refused with `RoleNotAccepted: examine`, and the refusal names the outcome the verdicts derive and the close that publishes it. To change the outcome, change a verdict and close again.

`open --from-current` reconstructs observations from the published cited text in first-citation order over E IDs in numeric order, coalescing identical texts. These draft-local O IDs are issued afresh; the published handoff stores interned text references, not O IDs. Examinations published before citations existed still decode and render, but closing a new examination requires citations.


## Verdict preservation and withdrawal

Verdicts are keyed by E IDs. An expectations revision that omits E2 withdraws only `examination.E2`. Product retirement can withdraw an expectation row and cascade to its verdict. The verdict notice's WHY names the original row, such as `expectations.rows[1] (E2) was withdrawn.`, not merely the retired product promise. Unrelated acceptance changes do not clear examination.

Remaining verdicts are preserved, but a partial examination is not complete. Upstream replacement does not print a new `accepted` result. `examine close` requires the entire current E-key set.

After an expectations revision, the root can give a fresh examination prompt to the examiner. The examiner records the verdicts and closes. Notices supply guidance only, not automatic invocation. Retained IDs do not prove that evidence is current.


Returns written or unchanged paths. Refusals: MissingFact, PartInvalid, ConfigurationMalformed, HandoffInvalid, RoleNotAccepted, DanglingReference, UncitedVerdict. Resolve unmet expectations before declaring delivery complete.
