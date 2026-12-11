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
