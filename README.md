# Python course kit

Local exercise checks for the Python course. You write code in `work/`, the kit checks it on your
Mac (or Linux) with CPython 3.15, and passed checks show up on the skill map of the course site
once you link this device.

Other languages: [Русский](README.ru.md), [Suomi](README.fi.md).

## Install

You need [uv](https://docs.astral.sh/uv/) 0.13.1 or newer and git. The boss `boss-typed-devkit`
also needs [Node.js](https://nodejs.org/) (the command `node` on PATH): it runs pyright, and
without `node` its check fails with `Node.js is required for this boss`. From the kit folder:

```sh
uv sync
uv run pycourse doctor
```

`uv sync` installs Python 3.15 if needed and the kit dependencies. `doctor` prints `ok` lines for
Python, the course index (`course/index.json`), the exercise folders and the imports; git missing
is only a warning. It checks git by running `git --version`, so the macOS stub that only offers to
install the developer tools also gets that warning. Such a git that is found but fails is more
than a warning for `check`, `link` and `send`: they stop with exit code 4 and send nothing,
because the kit cannot make sure the key is not in a repository (see "Link this device"). Without
any git they run without that check. `doctor` also prints the settings folder of the kit
(see "Link this device") and the kit files in it; when the folder cannot be used (a relative
`PYCOURSE_HOME`, or a file where a folder of its path should be), doctor still runs the other
checks and prints a `fail` line about the folder. It also prints a `fail` line and exits with code
4 when the kit cannot write to the settings folder, or cannot create it in the nearest folder
above it that exists.

## Language

Messages follow `LANG` until you choose a language. To save a choice (`ru`, `en` or `fi`):

```sh
uv run pycourse lang en
```

For a single call, put `--lang` before the command:

```sh
uv run pycourse --lang en status
```

`--lang` wins over everything, then the `PYCOURSE_LANG` variable, then the saved choice, then
`LANG`.

## First check in a few minutes

```sh
uv run pycourse start log-first-line
# edit the files in work/log-first-line/
uv run pycourse check log-first-line
```

`start` copies the starter files into the work folder of the exercise (`work/log-first-line/`
here) and never overwrites your files. The task text is in the exercise folder under `course/`;
`uv run pycourse where EXERCISE_ID` prints the path of the task file in your language, or of the
Russian `README.ru.md` when there is no translation yet. When a check fails it prints
`reason: ...` (for example `tests-failed` or `work-missing`) and an explanation.

Some bosses have a `scaffold/`: `uv run pycourse start EXERCISE_ID --scaffold` copies the starter
files of that boss into its `work/` folder again. Like `start`, it never overwrites a file that is
already there, so it only restores the files you deleted; to start a file over, delete it first.

## Work before linking

You do not need an account to start. A passed check is saved on this computer and waits in a local
queue; one pass per exercise per day is kept, a repeat on the same day is only reported.
`uv run pycourse status` shows your results, the queue and the link state. When you link later,
the saved results are sent with the same ids, so nothing is counted twice. Send results within 72
hours to keep your day streak: while no server is configured or the device is not linked, `check`
and `status` warn about results older than 48 hours.

## Link this device

1. On the course site, open your profile and create a device key (it starts with `pcdk_`). The
   site shows it only once.
2. Run `uv run pycourse link` and paste the key when asked. The key is not shown on the screen and
   is never accepted as a command argument. You can also pipe it in, for example
   `pbpaste | uv run pycourse link`.
3. The kit prints your GitHub login and sends the queue. Later passed checks are sent right after
   `check`; `uv run pycourse send` sends by hand, and `check --offline` (or `PYCOURSE_OFFLINE=1`)
   only saves.

The site address comes from `api_origin` in `kit.toml`; the `PYCOURSE_API_ORIGIN` variable, when
set (even to an empty value), replaces it. While the address is empty, your results simply stay in
the queue: `link` exits with code 5 after you paste a well-formed key, and `send` exits with code
5 on a linked device (on a device that is not linked it exits with code 6 first).

If a proxy refuses a small request as too large (413), sending stops and your results stay in the
queue. The kit marks only the one result that was refused when it was sent alone; when another
result is refused alone in a later send, or the marked one gets through, the old mark is cleared.
Marks are kept per account and site, so a send for one account never clears the mark of another.
The next `send` tries the marked result last, after the others. If it is refused every time,
`uv run pycourse send --skip-refused` drops only that result from the queue without sending it and
sends the rest. It drops only the marked result of the account and site the device is linked to
right now. If the device was linked again while the command waited for another send, it stops
with exit code 5 and says that the device was linked again; it drops and sends nothing. The
same happens if another send moved the refusal mark while the command waited: nothing is skipped
and the command exits with the link-changed code (5) - run it again. The
dropped result is not sent again. If an earlier attempt reached the site before its response was
lost, it may already be there. On this computer `status` shows it as "not sent, skipped by you"
(`skipped` in `status --json`), never as rejected by the server. To count that exercise on the
site for sure, run its `check` again.

Only one command sends at a time: when `send` or the send after `check` or `link` starts while
another one is sending, it prints that another command is sending, waits for it to end and then
sends what is still in the queue. `link` (while it saves the new link) and `unlink` wait for a
running send the same way: that send finishes with the key it started with, and nothing is sent
after `unlink`.

Where the key lives: in the settings folder, never in the kit folder. That folder is
`PYCOURSE_HOME` when it is set and not empty (it must be an absolute path: a relative one gives
exit code 4 with an explanation; note that `~` inside quotes is not expanded, so write
`PYCOURSE_HOME="$HOME/folder"`, not `PYCOURSE_HOME="~/folder"`), else `$XDG_CONFIG_HOME/python-course/` when `XDG_CONFIG_HOME` is an absolute path,
else `~/.config/python-course/` (an empty or relative `XDG_CONFIG_HOME` is ignored). It also holds
`state.json` with your local results. `uv run pycourse doctor` prints this folder and the kit
files in it.

The kit keeps this folder private. When other users can read or enter the default folder or the
`XDG_CONFIG_HOME` one (for example after restoring a backup), the kit sets it to mode 0700 and
prints a warning. A folder you set with `PYCOURSE_HOME` may hold data of other programs, so the
kit never changes its mode: when other users can read or enter it, the kit refuses to run (exit
code 3) and says how to fix it: `chmod 700` on that folder if it is only for the kit, or another
folder in `PYCOURSE_HOME`. When other users can read the key file, `check`, `link` and `send` set
it to mode 0600 and print a warning; other commands do not read the key and leave its mode as it
is. When a fix fails or the kit cannot open the folder at all, it refuses to run (exit code 3)
and does not use the key. A folder that other users can write to is always refused (exit code 3).
A path to the folder that cannot be used, for example one that runs through a file, gives exit
code 4 and a message that names the path and where it came from (`PYCOURSE_HOME`,
`XDG_CONFIG_HOME` or the default `~/.config/python-course`), so you know which setting to fix. Help (`--help`) never checks the folder, even when
`PYCOURSE_HOME` is relative.

To remove the kit data from this computer, delete only the kit files: `state.json`,
`state.lock`, `send.lock`, `device-key`, the backups `state.json.bak-...` and leftover temp files
`.state.<16 hex digits>.tmp` and `.device-key.<8 characters>.tmp`. `doctor` lists only regular
files with exactly these names. The default folder `~/.config/python-course/` holds only
these and can be deleted as a whole; a folder set with `PYCOURSE_HOME` or `XDG_CONFIG_HOME` may
hold files of other programs, so do not delete that folder itself.

Never commit the key. When the kit folder is a git repository, the kit refuses to run `check`,
`link` and `send` (exit code 3) when git tracks the key file, or when a key appears in a file name,
in a tracked text file or in an untracked text file that git does not ignore. Files ignored by git
(your solutions in `work/` among them) and binary files are not scanned, so do not paste the key
there either. When no git is installed, this check is skipped. When git is found but fails (for
example the macOS stub that only offers to install the developer tools), `check`, `link` and
`send` stop with exit code 4 instead, while `doctor` only warns. Revoke a key in your profile at
any time; `uv run pycourse unlink` removes it from
this computer and keeps your local results.

If the kit says that `state.json` is damaged or comes from a newer kit, run
`uv run pycourse repair-state`: it keeps a backup copy next to the file and creates a new state
file.

## Hints

Every boss and many exercises have authored hints:

```sh
uv run pycourse hint EXERCISE_ID
```

Each call gives the next hint (after the last one it repeats). Once you have taken a hint, it is
noted in every later passed check of that exercise. Kit exercises give the same points with or
without hints. A hint from the tutor (`/hint`, which runs `hint --mark-only`) is noted the same
way, but it does not use up an authored hint: the next `hint` call still shows the next one you
have not seen. Hints are written in Russian first; if your language has none yet, you get the
Russian text. The whole course can be done with these hints alone.

## Tutor in Claude Code (optional)

Open the kit folder in Claude Code and use:

- `/hint EXERCISE_ID` - one hint that helps you look at the task from a new angle, without the
  solution;
- `/boss-review EXERCISE_ID` - a review of a boss you have already passed;
- `/practice` - small practice tasks for your weakest topics.

Privacy: the tutor sends your code, kit files and the conversation to the model provider of
Claude Code. The course site and the kit send nothing to a model. Before the first use every
command runs `uv run pycourse tutor-consent` and shows the notice; to agree, run
`uv run pycourse tutor-consent --accept` yourself in your terminal. To withdraw consent, run
`uv run pycourse tutor-consent --revoke`. Consent is given per account: consent given before
`link` belongs to the unlinked device, so after `link` the tutor asks again (exit code 7) until
you run `tutor-consent --accept` for the linked account. Consent is asked once per account on
this computer: an account that has not agreed here yet and an `unlink` ask again, while linking
again to an account that already agreed here reuses its consent. The consent check runs inside the tutor command, so
the command and the text you type after it (for example after `/hint`) already reach the model
through Claude Code before the check; the consent governs what the tutor reads after that, such
as your exercise files.

Only `/practice` learns your progress, and only from `uv run pycourse status --tutor`; `/hint`
and `/boss-review` do not run `status` (`/boss-review` asks you to run `check` yourself and tell
it only whether the check passed, exit code 0, or not). With consent, `tutor-consent` also prints
a `link:` line: an opaque marker that changes with every `link` and `unlink` (`none` when the
device is not linked) and never names the account. The tutor commands note it and, after every
pause in which they wait for your answer, run `tutor-consent` again and stop if consent is
missing or the marker changed, so withdrawn consent, a relink or an account switch during the
pause never lets them read files or mark a hint. `hint ID --mark-only` itself exits with code 7
when the linked account has no consent. Of your files the tutor commands may read only the `.py`
files in the work folder of the exercise, the `pyproject.toml` directly in that folder if there
is one, and the `.py` test files of the exercise; no other file that is not a `.py` file. Of the
course materials they may also read the task text (the file named by `readme` in
`uv run pycourse where ID --json`) and `course/index.json`. The tutor view prints JSON with
exactly the kit language (`locale`), the ids of your passed exercises (`passed`) and the number
of hints taken per exercise (`hintsUsed`): no login, GitHub id, times, delivery status or data of
other accounts. It checks your consent from
the same data; without consent stdout stays empty, a short warning goes to stderr and the exit
code is 7. `tutor-consent`, `status --tutor` and `hint ID --mark-only` never print the path of the settings folder or an error traceback, not
even in warnings and errors and not even with `PYCOURSE_DEBUG=1`: they only name "the kit settings folder" and point to
`uv run pycourse status`, which you run yourself to see the details.

The kit's Claude Code settings (`.claude/settings.json`) tell Claude Code not to run `link`,
`unlink`, `repair-state` and `tutor-consent --accept` (including common variants such as
`--lang ru` before the command), and not to read or edit the default settings folder
`~/.config/python-course/`, `.env*` files and `device-key*` files. Of `status` they allow only
`status --tutor`. These rules are a safeguard,
not a guarantee: your own Claude Code settings can allow more, and the consent is still meant to
be given by you in your own terminal. The tutor commands also tell
the model never to read the settings folder (wherever it is) and never to run `send` or `check`.
If you moved the settings folder with `PYCOURSE_HOME` or `XDG_CONFIG_HOME`, only these
instructions protect it, not the settings file.

## New kit version

When you move to a new version, clone the kit into a new folder and copy your `work/` folder into
it. The settings folder is outside the kit, so your link and local results stay.

A plain `pytest` run from the kit folder does not look into `course/` and `work/`: exercise tests
run one exercise at a time through `uv run pycourse check`.

## Commands

| Command                              | What it does                                                              |
| ------------------------------------ | ------------------------------------------------------------------------- |
| `start EXERCISE_ID [--scaffold]`     | Copy missing starter (or scaffold) files into `work/`.                    |
| `check EXERCISE_ID [--offline]`      | Check your solution, save a pass, send if linked.                         |
| `status [--json\|--tutor]`           | Results, queue and link state / the tutor view. No network.               |
| `where EXERCISE_ID [--json]`         | Task text and work folder paths.                                          |
| `hint EXERCISE_ID [--mark-only]`     | Next authored hint / only record that the tutor gave a hint.              |
| `link` / `unlink`                    | Link this device with a key / remove the key.                             |
| `send [--skip-refused]`              | Send the queue / first drop the result a proxy refused alone (413).       |
| `lang LANGUAGE`                      | Save the language: `ru`, `en` or `fi`.                                    |
| `tutor-consent [--accept\|--revoke]` | Show the tutor privacy notice / give or withdraw consent.                 |
| `repair-state`                       | Back up a damaged `state.json` and start a new one.                       |
| `doctor`                             | Check Python, the course files and the imports; show the settings folder. |

Square brackets mark optional parts. Run each as `uv run pycourse COMMAND`. Help (`--help`, also
after a command) does not read your saved language, so ask for it in your language with `--lang`:

```sh
uv run pycourse --lang en --help
```

## Exit codes

| Code | Meaning                                                                                                                             |
| ---- | ----------------------------------------------------------------------------------------------------------------------------------- |
| 0    | Success.                                                                                                                            |
| 1    | The check did not pass. See the `reason:` line.                                                                                     |
| 2    | Unknown command, option or exercise id, or a malformed key.                                                                         |
| 3    | Safety refusal: git tracks the key, the key or settings folder is in the kit, or they could not be made private.                    |
| 4    | Environment problem: wrong Python, bad settings path, damaged `state.json` or course index, bad server data.                        |
| 5    | Server unavailable or not configured yet, or the device was linked again or the refusal mark moved while `send --skip-refused` waited. Your results are kept. |
| 6    | Device not linked or key rejected: link again.                                                                                      |
| 7    | The tutor needs your consent (`tutor-consent`).                                                                                     |
| 130  | The command was stopped with Ctrl+C.                                                                                                |
