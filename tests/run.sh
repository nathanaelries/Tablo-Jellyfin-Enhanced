#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
image=${1:-localhost/tablo-jellyfin-enhanced:test}
for test in tests/test-*.js; do
    echo "$test"
    podman run --rm --network none -i "$image" node - < "$test"
done
python3 -B guard/test_guard.py
python3 -B tests/test_scope.py
python3 -B tests/test_captions.py
