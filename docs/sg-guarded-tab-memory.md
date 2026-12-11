# SG guarded tab memory experiment

This changes native Chromium's urgent page discarding policy. It is off by
default. Activate an independently built test browser with
`--enable-features=SgGuardedLargestTabDiscard` and a separate
`--user-data-dir`; do not point it at your regular browser profile.

The feature preserves Chromium's eligibility checks and uses only eligible,
unfocused, invisible tabs whose top-level page has settled. Within this
set, prefer one larger estimated reclaim over the most-stale candidate only
when both measurements are known and the gain is at least 64 MiB. If the
experiment declines a discard, critical pressure may persist; test memory
pressure and browser stability before wider use.

Estimates are renderer RSS apportioned across frames, not guaranteed freed
bytes. Chromium's loaded-idle state does not establish that a late fetch,
WebSocket, or event stream is inactive. The existing browser exclusions
remain honored. This experiment does not add arbitrary-site streaming detection.

Build using the upstream Linux instructions, then run
`out/Default/unit_tests --gtest_filter='PageDiscardingHelperTest.SgGuardedLargest*'`.
Compare the same native build with the feature off/on, using separate
profiles and repeated pressure workloads before judging memory recovery,
reload latency, draft integrity, and active-stream survival. Only the isolated
C++ ranking helper was compiled in this initial change; the complete browser
and its integration tests have not been built or run.

## Reproducible component smoke test

Run `python3 tools/sg_guarded_tab_memory_smoke.py` with a C++17 compiler.
The script extracts the actual `PreferHigherReclaim` helper and promotion
block from `page_discarding_helper.cc`, then compiles those exact snippets
against small data-only fixtures. It checks the 64 MiB boundary, missing
estimates, integer limits, tie order, preservation of the remaining upstream
order, and the disabled feature. It prints the source SHA-256 with its result.

This is not a Chromium build. It does not compile the browser APIs or establish
draft, active-stream, or browser stability guarantees. The six native
`SgGuardedLargest*` integration tests in `page_discarding_helper_unittest.cc`
must still be built and run in Chromium. They cover a large idle candidate,
busy-page exclusion, a small gain, an unknown baseline, an exact 64 MiB gain,
a visible protected page, and the disabled feature (some tests cover multiple
conditions).

## Build the native fork

Use a dedicated Linux x86-64 build machine and a fresh directory, with at
least the RAM and free disk required by [the upstream build instructions]
(linux/build_instructions.md). Leave extra room beyond the documented
minimum for dependencies and build outputs. This does not require a GPU.

After following upstream instructions to install `depot_tools` and running
`fetch --nohooks --no-history chromium` in that fresh directory:

```sh
cd src
git remote add sg https://github.com/Marxist-Leninist/chromium.git
git fetch --depth=1 sg sg-guarded-tab-memory
git checkout --detach FETCH_HEAD
git rev-parse HEAD
gclient sync --nohooks --shallow
./build/install-build-deps.sh
gclient runhooks
gn gen out/sg --args='is_debug=false is_component_build=true symbol_level=0 blink_symbol_level=0 v8_symbol_level=0'
autoninja -C out/sg -j 4 chrome unit_tests
out/sg/unit_tests --gtest_filter='PageDiscardingHelperTest.*'
```

Record the printed commit, actual compiler/build output, native test results,
and browser version. Launch the resulting browser as an ordinary user with
a new temporary profile and `--enable-features=SgGuardedLargestTabDiscard`.
Keep a second temporary profile for the same binary with the feature disabled.
Do not reuse a Chrome/Edge profile or run with `--no-sandbox`.

Run matched workloads before claiming a memory improvement: same pages,
same idle/visible state, and same pressure event, with paired feature-off/on
runs. Measure actual recovered memory and reload latency, and verify saved
draft text and uninterrupted streams. Renderer RSS estimates alone are not
evidence of actual recovered memory. Until that is done, this branch is an
experimental source change with component checks, not a tested browser release.
