# Intel GPU candidate

This candidate changes Silo to confined root, adds the GPU extension with
`mesa-2404`, and stages Intel OpenCL on amd64. PostgreSQL and pg-dump remain
unprivileged. AMD H.264 hardware encoding has passed a physical-machine probe;
Intel, NVIDIA and Silo's own hardware-transcoding path still need validation.

The clean build fetches upstream `main`; its source revision is
`0a631fb9cba82de78c6461a6edcc9a2291957354` (2026-11-27), newer than the recovery
build's `59a7981c`. Back up before testing: this also brings upstream changes,
rather than only changing GPU packaging. Snap reverts do not undo database
migrations.

## Build validation

Built on 2026-11-27 with `snapcraft pack --use-lxd`, version
`0+git.20261127.0a631fb9`. The artifact is 400,916,480 bytes; use the adjacent
`.sha256` file to verify transfers.

- 18 Python packaging/probe tests and six Node migration simulations passed.
- ShellCheck and recipe shell syntax checks passed.
- Packed launchers and hooks match the source files, including post-refresh.
- Static ELF dependency checks passed for the database tools and Node using
  only the snap and core24; GPU applications/drivers were checked with the
  Mesa provider as well. Intel VA-API/OpenCL files and layouts are present.
- Node 24.22.2, PostgreSQL/pg-dump 18.7 and Jellyfin FFmpeg 8.1.3 successfully
  ran version commands using the core24 loader outside confinement.
- Snapcraft emitted nonfatal warnings about the deliberately retained private
  Jellyfin graphics libraries and unused libraries.
- `review-tools.snap-review` failed its SquashFS repacking checksum check.
  A separate repack also produced a different checksum; the cause remains
  unresolved. File listings differ in some encoded directory sizes, with no
  listed file, permission or ownership changes. This is a local test artifact,
  not a package that has passed store review.

Installed-snap fresh installation, upgrade and rollback lifecycle checks remain
pending. The simulation and payload checks do not validate those behaviours.
For the subsequent AMD GPU result, see below and [HARDWARE.md](HARDWARE.md).
The execution policy blocked commands in the LXD test shell, so the real-file
migration test could not run there.

## Install on an existing test server

First make the database, encryption-key and data backups described in the
[README](../README.md#media-state-and-backups). Keep the recovery snap available.
Copy `silo-server_gpu-test_amd64.snap` to the server, then:

```sh
sudo snap install mesa-2404
sudo snap install ./silo-server_gpu-test_amd64.snap --dangerous
sudo snap connect silo-server:gpu-2404 mesa-2404:gpu-2404
sudo snap connect silo-server:opengl
sudo snap restart silo-server
snap services silo-server
sudo snap logs silo-server -n=100
```

Existing port and database settings are retained. The post-refresh hook migrates
only the private Silo data directory, before services restart. It does not
follow media symlinks or change the bundled database's ownership. Hard links,
unexpected owners, cross-filesystem directories and special files in the
private tree cause migration to fail. Keep media mounts under `/mnt` or
`/media`; reserve `common/silo` for application state. The filesystem check
does not detect bind mounts from elsewhere on the same filesystem.

The provider connection is required even on a machine using software encoding.
For a first installation, also connect `removable-media` and change
`jellyfin-port` if another service uses 8096, as described in the README.

## Intel checks

### Known issue in the 2026-11-27 artifact

Testing on 2026-12-02 found that `gpu-smoke` cannot execute the base snap's
`/usr/bin/timeout`. FFmpeg never starts in that case; this is not a GPU failure.
The source now stages coreutils and calls `$SNAP/usr/bin/timeout` explicitly,
but the existing candidate artifact does not contain that fix. To test VA-API
with the existing artifact, run the timeout outside confinement:

```sh
sudo timeout --kill-after=5s 30s snap run silo-server.ffmpeg \
  -hide_banner -nostdin -loglevel verbose \
  -init_hw_device vaapi=va:/dev/dri/renderD128 -filter_hw_device va \
  -f lavfi -i testsrc2=size=640x360:rate=30 \
  -vf 'format=nv12,hwupload' -c:v h264_vaapi \
  -frames:v 60 -an -f null -
```

The reported AMD Vega M GH device successfully initialized `radeonsi` through
the snap's `vainfo` command. On 2026-12-02, the direct FFmpeg command above also
passed on candidate x1: 60 frames encoded with `h264_vaapi`, H.264 High profile,
exit code 0. It reported 0.26 seconds elapsed and 7.47× speed for this short
640×360 synthetic sample; this is not a sustained playback benchmark.
Hardware decoding, HEVC encoding, HDR and Silo's own transcoding path remain
untested. Use VA-API for that AMD device; QSV requires an Intel device.

### Probe commands

Confirm the device name with `ls -l /dev/dri/`. Use the correct node below:

```sh
sudo snap run silo-server.vainfo --display drm --device /dev/dri/renderD128
sudo snap run silo-server.clinfo -l
sudo snap run silo-server.gpu-smoke vaapi /dev/dri/renderD128
sudo snap run silo-server.gpu-smoke qsv /dev/dri/renderD128
sudo snap run silo-server.gpu-smoke opencl /dev/dri/renderD128
```

The probes use generated frames, discard output and time out after 30 seconds.
Run them individually and retain their output, including failures. A VA-API
pass with a QSV failure is useful evidence; support depends on the Intel model
and runtime. OpenCL initialization is a separate requirement for Intel HDR
tone mapping, and is not proof that tone mapping works.

Then use a normal SDR video in Silo and select a lower bitrate/resolution to
force transcoding. Check logs for the selected hardware encoder, play for
several minutes, seek, and restart the service. Repeat with an HDR title as a
separate test. See [HARDWARE.md](HARDWARE.md) for the acceptance matrix.

## Return to the recovery build

The new service creates root-owned files. Prepare those files before installing
the old build, which runs Silo as `_daemon_`:

```sh
sudo snap run silo-server.prepare-revert
sudo snap install ./silo-server_recovery_amd64.snap --dangerous
sudo snap start silo-server
snap services silo-server
```

Alternatively, use `sudo snap revert silo-server` after `prepare-revert` if
the previous installed revision is the intended recovery build. Do not restart
the GPU candidate between preparation and reverting. Database schema changes
are not reversed by this command; restore backups if upstream requires it.
