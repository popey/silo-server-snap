#!/bin/bash
# Run as root in the disposable Snapcraft LXD builder, not on user data.
set -euo pipefail
[[ "$(id -u)" == 0 ]] || { echo 'Requires root in the test container' >&2; exit 1; }
recipe="${1:?Pass the source directory}"
node="${2:?Pass the built Node executable}"
work="$(mktemp -d /tmp/silo-ownership-test.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/silo/nested" "$work/outside"
printf 'preserve artwork\n' > "$work/silo/nested/art"
printf 'do not change external media\n' > "$work/outside/media"
ln -s "$work/outside" "$work/silo/media-link"
chmod 0700 "$work/silo" "$work/silo/nested"
chmod 0600 "$work/silo/nested/art"
chown -R 65534:65534 "$work/silo"
original="$(sha256sum "$work/silo/nested/art")"
run_migration() {
    # Model the important DAC restrictions using real kernel capability checks.
    # AppArmor/seccomp and snap lifecycle require separate installed-snap tests.
    SNAP_COMMON="$work" setpriv --bounding-set=-dac_override,-dac_read_search,-fowner \
        "$node" "$recipe/snap/local/lib/migrate-silo-data.cjs" "$1" 65534
}
run_migration root
[[ "$(stat -c %u "$work/silo/nested/art")" == 0 ]]
[[ "$(stat -c %a "$work/silo/nested/art")" == 600 ]]
[[ "$(stat -c %u "$work/outside/media")" == 0 ]]
[[ "$(sha256sum "$work/silo/nested/art")" == "$original" ]]
run_migration root
run_migration _daemon_
[[ "$(stat -c %u "$work/silo")" == 65534 ]]
[[ "$(stat -c %u "$work/silo/nested/art")" == 65534 ]]
# A hard link must fail migration and restore the directory owners.
ln "$work/silo/nested/art" "$work/outside/hardlink"
if run_migration root; then
    echo 'ERROR: hard-linked data was accepted' >&2
    exit 1
fi
[[ "$(stat -c %u "$work/silo")" == 65534 ]]
[[ "$(stat -c %u "$work/silo/nested")" == 65534 ]]
[[ "$(stat -c %u "$work/outside/hardlink")" == 65534 ]]
echo 'PASS: real-file migration, retry, rollback, contents and link protection with DAC capabilities dropped'
