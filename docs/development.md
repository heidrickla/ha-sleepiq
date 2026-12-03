# Development

`python tools/validate_local.py` runs the offline checks: the vendored files against the baseline, translations against icons and code, every user-facing exception translated, the manifest's published URLs against private address space, the brand images against their required sizes, `PARALLEL_UPDATES` on every platform, no `_attr_name` or `_attr_icon` left anywhere, the quality scale complete, every rule filed `done` against the mechanism it would need to be true, every text file `git ls-files` reports against the development addresses, host names and infrastructure phrases the scans refuse, every blob and commit message in the object database against the same address matchers, and `git ls-files --cached` against the paths a clone must never carry.

The host-name and phrase halves need their input from outside the tree, because writing it into a published file is the disclosure the scans exist to prevent.

| Half | Variable | File read when the variable is unset |
| --- | --- | --- |
| Development host names | `HA_DEV_HOST_NAMES` | `~/.config/ha-dev-hosts.txt` |
| Infrastructure phrases | `HA_DEV_PRIVATE_PHRASES` | `~/.config/ha-dev-phrases.txt` |

Either variable holds the values directly or holds the path of a file listing them. Both fallback paths are outside every clone, so no clone can stage the input and nothing here asks a reader to create a file inside the tree. An in-tree fallback was the previous design: git ignored that path through `.git/info/exclude`, which no clone receives, so in a fresh clone the file the fallback asked for was a staged file and a scan failure.

An absent input is a failure off CI, so a clean local exit means the half ran. Under `CI` it is a note naming the variable, because no workflow supplies either input. The object-database scan refuses a shallow clone for the same reason: a depth-1 checkout holds one commit object, so every message below the tip goes unread.

| Half | Where it runs | Observed 2026-09-16 |
| --- | --- | --- |
| Address literals, URL hosts, bare private host names, and one control per rule | CI and locally | A clone with no name input and `CI=true` exits 0 and prints the note naming `HA_DEV_HOST_NAMES`; the same clone with any one of the three matchers replaced by one that matches nothing exits 1 on that rule's control |
| Development host names, and the control proving the name rule fired | Locally only | The same clone with `HA_DEV_HOST_NAMES` set to a name the tree carries exits 1 and reports the file, the line and the rule |
| Infrastructure phrases, and the control proving the phrase rule fired | Locally only | The same clone with `HA_DEV_PRIVATE_PHRASES` set to a phrase appended to `README.md` exits 1 and reports the file, the line and the rule |

A development host name written into the tree is caught by the run a maintainer makes before pushing, and by nothing in CI.

The phrase half covers prose that names private CI topology, account structure or lab tooling and contains no host, no address and no private suffix, which is a class no address matcher can see. It reads the published tree only. The object database holds commit messages of that class which no rewrite here can reach, so a matcher over them would refuse history rather than the next commit.

`.gitignore` cannot keep a working-copy path out of a clone: the ignore file ships, so its rules describe the files they hide, and a rule moved to `.git/info/exclude` protects the one machine that holds the file. `refuse_unpublished_paths` fails instead when `.claude/`, `.cursorrules`, `AGENTS.md`, `CLAUDE.md` or `docs/local/` is tracked, and that check travels with the tree. The tree scan skips `docs/local/`, so a maintainer's notes beside the repository are neither read nor named in a failure.

A matched string is printed locally, because it is what the maintainer greps for, and withheld when `CI` or `GITHUB_ACTIONS` is set to anything but `0` or `false`. The file, the line and the rule that fired are kept either way. Nothing derived from the string is printed: a truncated digest of a short host name is confirmable against a candidate list. The environment decides rather than a flag, because a workflow that forgot the flag would publish the string.

The object scan withholds the matching object's SHA under the same rule. A SHA is a complete retrieval key on a public repository, through `git cat-file -p` in any clone and through the REST blob endpoint with no clone at all, so printing it beside a withheld string publishes what the string was withheld for. The number of failure lines is the number of matching objects, and a maintainer reads the SHAs from a local run.

The object scan counts what it did not read beside what it did: a blob that is not UTF-8 and a blob over the size limit leave the pass without a hit, and a count of scanned objects alone reads as coverage.

No repository secret carries the names in. An undefined secret expands to the empty string, which reads as coverage and is not, and a defined one would put the name into the public run log the first time the name half matched.

A commit message that quotes the pinned address table is exempt from the object scan by the sha256 of the message, the part after the commit headers, with the reason on each entry, so a history rewrite keeps the exemption. A version of `tools/_netblocks.py` is exempt by its file name in the tree. The scan prints how many blobs it exempts by file name and how many commits by their message.

`python tools/make_brand.py` regenerates `custom_components/sleepiq_massage/brand/` and measures what it wrote.

`python -m pytest tests -q` runs both suites: the massage model tests, which need only `asyncsleepiq`, and the Home Assistant layer tests, which need `pytest-homeassistant-custom-component`.

`tests/winposix.py` carries every shim the Home Assistant suite needs on a Windows workstation. Each one returns immediately on anything but Windows, so none of them does anything on the Linux CI runner. Three blocks stop the suite; the table is what each removal measured.

| Blocker | Shim | Measured with the shim removed, 2026-09-16 |
| --- | --- | --- |
| `homeassistant/runner.py` imports `fcntl` and `homeassistant/util/resource.py` imports `resource`, both while pytest is still loading the harness plugin | `install_posix_modules()`, at import | Session aborts on `ModuleNotFoundError: No module named 'fcntl'`, 0 collected |
| `pytest_socket` refuses the `socket.socketpair()` the proactor loop builds its wakeup pipe from | `install_socketpair_escape()` | 77 errors, the whole `tests/ha` directory |

`use_selector_event_loop()` is a fourth shim and stops none of this suite. `aiodns`, which aiohttp resolves with, refuses the proactor loop Home Assistant picks on Windows. Measured 2026-09-16 with the call replaced by a no-op and the loop factory left as `ProactorEventLoop`: 77 passed, the same count as the pristine run. It guards the first test here that resolves a name.

`pyproject.toml` loads the module with `-p tests.winposix`, which pytest handles before the entry point plugins. `tests/ha/conftest.py` calls `install_ha_layer_shims()` for the socketpair escape and the selector loop, which need Home Assistant importable. Run pytest as `python -m pytest`, on either platform, so the repository root is on `sys.path`: a bare `pytest` stops with `Error importing plugin "tests.winposix"` unless the root is on `PYTHONPATH`. CI runs it as a module for the same reason.

On Windows the first test of a session can still fail the harness's own teardown check on a lingering shutdown thread; the assertions themselves run.

The GitHub Tests workflow is the check that counts: ruff, both suites over one coverage total gated at 95%, mypy in strict mode with Home Assistant installed, and the validator, on every push.


## Keeping in sync with core

When Home Assistant updates `sleepiq`, this copy does not follow.

`docs/UPSTREAM-BASELINE.txt` records the SHA-256 of each file as copied from `home-assistant/core` at tag 2026.8.2, and marks the files this project modifies. To resync:

```bash
# fetch the same files at a newer tag and compare against the baseline
curl -s -o /tmp/select.py   https://raw.githubusercontent.com/home-assistant/core/<tag>/homeassistant/components/sleepiq/select.py
sha256sum /tmp/select.py
```

A changed hash means upstream moved and that file needs this project's changes re-applied. `NOTICE` lists exactly what those are, file by file. Every file is marked `modified`: naming, icons and error handling run through all seven platforms, so there is no untouched file to compare byte for byte. The recorded hashes remain the starting point of the next resync diff, and `python tools/validate_local.py` checks that every modified file is described.

