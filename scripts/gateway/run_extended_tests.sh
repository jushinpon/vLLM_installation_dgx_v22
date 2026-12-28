#!/usr/bin/env bash
# run_extended_tests.sh - the heavier post-deployment test sequence (T2..T7).
# Run on the master in a low-traffic window (creates load and briefly touches
# the backend in resilience_drill.sh).
#   1) client parameter compatibility (G9)
#   2) gateway error bodies incl. 429 burst (G10 + burst)
#   3) concurrency / quota / abort / reload-during-stream
#   4) long-context ladder (50K..300K + 4x100K concurrent)
#   5) resilience drills (normalizer restart, maintenance marker, recovery)
#   6) release gates G1..G10 afterwards
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"

echo "== 1) client compat ==";  python3 scripts/gateway/test_client_compat.py | tail -1
echo "== 2) error responses (with 429 burst) =="; python3 scripts/gateway/test_error_responses.py | tail -3
echo "== 3) concurrency / abort / reload =="; python3 scripts/benchmark/concurrency_and_abort_test.py | tail -5
echo "== 4) long-context ladder (50K/100K/200K/300K) =="; python3 scripts/benchmark/long_context_ladder_test.py 50000 100000 200000 300000 | tail -9
echo "== 5) resilience drills =="; bash scripts/gateway/resilience_drill.sh | tail -12
echo "== 6) release gates =="; bash scripts/gateway/run_release_gates.sh
