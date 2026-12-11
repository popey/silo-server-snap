# Silo FFmpeg packaging investigation

Investigated and implemented locally on 2026-12-09. The native core24 amd64 snap
has been built and its extracted runtime tested. Alan installed the test snap
and reported successful confined CPU and AMD probes on 2026-12-11. The release
audit below describes upstream's Trixie
binary, not our native build.

## Implementation status

The recipe builds the pinned Silo overlay on Jellyfin FFmpeg, with separate
Vulkan/nv-codec headers, libplacebo and SVT-AV1 parts. Jellyfin's GPU drivers,
VPL/MSDK runtimes and vainfo remain staged. The launcher selects the stable
`/opt/silo-ffmpeg/bin/ffmpeg` layout, with an adjacent matching ffprobe; the old
Jellyfin executable paths become compatibility symlinks. PostgreSQL's private
libraries are unchanged.

`snap/build/silo-ffmpeg.sh` runs upstream's FFmpeg-linked color tests, checks
filter availability and performs synthetic CPU HDR conversion during the build.
`tests/check_ffmpeg.py` checks the extracted amd64 runtime and probes encoded
output with ffprobe. `gpu-smoke cpu-tonemap` provides a confined diagnostic after
installation. The native amd64 FFmpeg part built successfully with Snapcraft
and LXD on 2026-12-09: upstream's linked colour unit suite passed, all required
filters were present, synthetic CPU HDR conversion succeeded, and invalid
dimensions were rejected. Full-snap assembly and the extracted-runtime checks
also passed. Subsequent installed-snap checks are recorded below; arm64 remains
unvalidated.

## Installed-snap checks reported on 2026-12-11

Alan ran both probes as root inside the installed `/snap/silo-server/x1` snap:

- `gpu-smoke cpu-tonemap`: Silo's AVX2 CPU filter processed synthetic 10-bit
  PQ/BT.2020 input, resized to 320x180 and produced BT.709 H.264 output through
  libx264. All 60 frames completed with exit code 0.
- `gpu-smoke vaapi /dev/dri/renderD128`: the radeonsi driver loaded for an AMD
  Radeon RX Vega M GH. GPU upload and `h264_vaapi` encoding completed all 60
  synthetic 640x360 frames with exit code 0.

These confirm CPU tone mapping and AMD H.264 hardware encoding under snap
confinement. They do not establish hardware decoding, GPU tone mapping, real
HDR image quality, sustained Silo playback or Intel/NVIDIA compatibility.

## Local build and validation

Built with `snapcraft --use-lxd` using unmodified server commit
`82d2a3b4265292df4242058ffd04a97eb7f43ed6`, then explicitly repacked as described
below. The reviewed artifact for testing is:

- File: `silo-server_silo-ffmpeg-test_amd64.snap`
- Snap version: `0+git.20261208.82d2a3b4`
- Size: 460,288,000 bytes
- SHA-256: `80191526e4009ecb1da9a7bd162359e3720de41756bf216b889ecfae3e52bb0f`
- Extracted both tools and resolved their dependencies against only the snap,
  core24 and mesa-2404. Both report `8.1.3-Silo-8.1.3-silo4`.
- Confirmed all four Silo Linux filters and the retained Jellyfin filters.
- Encoded synthetic HDR input through the CPU tone mapper and fused resize;
  ffprobe confirmed six H.264 frames, the requested width and BT.709 metadata.
- Exercised native x265 and SVT-AV1 encoders and invalid-dimension rejection.
- Checked Silo, Node, PostgreSQL tools, vainfo and Intel OpenCL dependencies;
  executed Silo's help, Node's version and PostgreSQL/pg_dump version commands.
- Verified packed launchers/hooks, GPU wrapper metadata, VA-API driver files,
  OpenCL layout targets, compatibility symlinks and licence/source manifests.
  Build headers, static archives and overlay sources are excluded from prime.
- Launcher/diagnostic unit tests, migration checks and ShellCheck passed.
- Full `review-tools.snap-review --verbose` passed on the explicitly repacked
  artifact, including its repack-checksum check. Compared all 11,167 extracted
  payload entries with the runtime-tested original: types, permissions, file
  contents and symlink targets are identical.

The original LXD output remains at
`silo-server_0+git.20261208.82d2a3b4_amd64.snap`, SHA-256
`d9a69d9a9fc6888b802561347e3a5ed4060b690c4d26bcc9414c2682bf88a624`.
It passed the runtime checks but failed the local review tool's repack-checksum
check. Following the tool's recommendation, extracted it and used
`snapcraft pack /path/to/extracted --output=/path/to/repacked.snap`; that output
passed review and was renamed to the testing filename above. Tools were
Snapcraft 9.3.0 and review-tools `0.48+20260921-1827UTC`. This establishes a local
workaround, not the cause of the original packing discrepancy or a Store approval.

The reused LXD builder initially had older PostgreSQL ICU files than the
freshly staged graphics runtime. `snapcraft clean postgres --use-lxd` followed
by rebuilding resolved that cache conflict; no library files were discarded to
hide it. Snapcraft's remaining lint warnings concern bundled GPU support
libraries and libraries it considers unused. Keep the drivers pending hardware
validation rather than deleting them solely on the basis of static analysis.

## Upstream change

- Server integration: [7d7e0b0 / PR #5972](https://github.com/Silo-Server/silo-server/commit/7d7e0b0ce87492549db97a7d49523144c6320244),
  merged 2026-12-08 at 00:25:56 UTC. Adds Silo FFmpeg discovery, tone mapping,
  GPU text-subtitle composition, capability probes and fallbacks.
- Server version bump: [43ab89a / PR #6044](https://github.com/Silo-Server/silo-server/commit/43ab89adabc7ac499d23f786e06acbb1e4f900fe),
  merged 2026-12-09 at 01:52:38 UTC, pins `8.1.3-silo4`.
- Server source inspected: `82d2a3b4265292df4242058ffd04a97eb7f43ed6`.
- FFmpeg source for that release:
  [89e3ef3](https://github.com/Silo-Server/silo-ffmpeg/tree/89e3ef3b46637849337cc00bc8e61efff5362a32).
  It applies Silo's filter overlay to Jellyfin FFmpeg `v8.1.3-2`, after that
  repository's Debian patch series. This is not just a renamed executable.
- The release API also reports `v8.1.3-silo5`, whose source change adds macOS
  packaging. Start by matching the server's explicit `silo4` pin rather than
  resolving an unpinned `latest` asset during a snap build.

The relevant Linux additions are `silo_tonemap`, `silo_tonemap_cuda`,
`silo_tonemap_opencl` and `silo_subtitles_cuda`. The VideoToolbox/Metal filters
are macOS-specific. Existing VA-API, QSV and NVENC codec paths still matter.

## Impact on the previous snap

There is no new unconditional Silo FFmpeg startup requirement in the inspected
server code. `internal/playback/remux.go` discovers Silo FFmpeg first, then
Jellyfin FFmpeg, then PATH. An explicit existing executable path wins over
discovery. `internal/tonemap/probe.go` probes Silo filters and retains
Jellyfin/stock alternatives; subtitle composition also has fallback handling.
This is source evidence, not an end-to-end playback test of the latest server.

The previous launcher explicitly exported
`SILO_FFMPEG_PATH=$SNAP/usr/lib/jellyfin-ffmpeg/ffmpeg`, so simply adding Silo
FFmpeg elsewhere will not switch the application. That environment variable
is a stored, enforced setting in current upstream: startup validates and writes
`playback.ffmpeg_path`, and disallows admin changes to it. Change the launcher's
value when the new binary is ready; do not add a separate database migration.

`ffprobe` must be switched together with `ffmpeg`: upstream derives its path
from the FFmpeg executable's directory. Media analysis and playback must use
the same matching pair.

## Local release audit

Downloaded the official `silo-ffmpeg-8.1.3-silo4-linux-amd64.tar.gz` and verified
it against the SHA-256 pinned in the server Dockerfile:

```text
4430c126b158003d8b38238458e267d8ef86c7c1ac63d0afa8abf4d03f1041e9
```

The Dockerfile's arm64 digest is
`3b323c5bfea7aadc053afe8cbc3958b4711234bf3f7a5c39348686486acdab7d`.
The arm64 release was not downloaded or executed in this investigation.

The Linux tarballs target Debian Trixie and dynamically link its media
libraries. They are not self-contained. The amd64 tarball contains `ffmpeg`,
`ffprobe`, the legacy Intel Media SDK runtime/plugins, and license/source
records. It contains neither `vainfo` nor Intel/AMD VA-API driver modules.

Compared both executables' ELF dependencies with the extracted 2026-11-27
GPU candidate, its Mesa provider and core24. Five direct dependencies are
absent from that payload:

| Required library | Finding |
| --- | --- |
| `libshaderc.so.1` | Jellyfin's private copy is named `libshaderc_shared.so.1`; do not assume those names are interchangeable |
| `libSvtAv1Enc.so.2` | Release uses SVT-AV1 2.3.0; Noble has 1.7 (`.so.1`), the inspected private Jellyfin stack has `.so.4` |
| `libx265.so.215` | Release uses x265 4.1; the inspected Noble runtime has `.so.199` |
| `libtheoraenc.so.1` | Additional runtime dependency, not present in the inspected candidate |
| `libtheoradec.so.1` | Additional runtime dependency, not present in the inspected candidate |

The actual core24 loader test fails immediately with:

```text
error while loading shared libraries: libshaderc.so.1:
cannot open shared object file: No such file or directory
```

This proves the release is not a drop-in replacement for our existing payload.
It does not prove that a complete, separately supplied runtime could never
work. In particular, the executable's highest required GLIBC version is 2.38,
below core24's 2.39: a glibc upgrade is not established as necessary. Supplying
missing files would still require checking transitive dependencies, symbol
versions and real execution on both architectures.

The inspected executable also has the literal RUNPATH `9ORIGIN/../lib`, rather
than `$ORIGIN/../lib`. Do not rely on it to find adjacent libraries. Our
packaging needs an explicit, validated library path or a correctly built
relative RUNPATH. No compatibility symlinks between different library ABIs
were made during this audit.

## Packaging design

Keep core24 and build the upstream Silo FFmpeg overlay and its required codec
dependencies natively for Noble. A verified Noble binary release from upstream
would be another option. Reusing the Trixie tarball would require maintaining
and testing its compatible dependency set, not just changing a source URL.

1. Add a dedicated `silo-ffmpeg` build part with pinned upstream sources. Fetch
   Jellyfin FFmpeg `v8.1.3-2`, apply its Debian patches, then run Silo's supplied
   `scripts/apply-overlay.sh`. Retain the upstream version banner and record
   exact source revisions. Do not patch the Silo server application.
2. Build a compatible codec/filter stack, following upstream's Linux build:
   libplacebo and its Vulkan/shader compiler dependencies, libass, OpenCL,
   VA-API, CUDA-LLVM and nv-codec-headers, plus the existing codecs. Audit Noble's
   development-package versions against FFmpeg's requirements; do not assume
   the Trixie package list can be copied verbatim. Keep amd64 VPL/legacy MSDK
   support and native arm64 builds. A working H.264-only binary is insufficient.
3. Install the matching tools and private libraries under
   `$SNAP/opt/silo-ffmpeg/{bin,lib,share}`. Add a layout binding
   `/opt/silo-ffmpeg` to `$SNAP/opt/silo-ffmpeg`. Use the stable configured path
   `/opt/silo-ffmpeg/bin/ffmpeg`, avoiding a revision-specific path in the
   persisted setting. Verify discovery and configured-path behaviour on refresh.
4. Change `snap/local/bin/silo-launch`, `apps.ffmpeg.command`, the global PATH
   and `snap/local/bin/gpu-smoke` to select the new pair. Add the new private
   library directory to the shared GPU environment. Update the diagnostic
   tests' fixtures and assert the launcher's chosen FFmpeg path.
5. Preserve the GPU extension, Mesa provider, `opengl`, Intel OpenCL layouts,
   private VA-API drivers, VPL/MSDK and `vainfo`. Initially retain Jellyfin's
   driver/runtime package if necessary; do not globally replace every
   `jellyfin-ffmpeg` path or remove the package before replacing those assets.
   Ensure any retained old FFmpeg executable is not selected accidentally.
   Check for library collisions after GPU cleanup, including PostgreSQL's
   private ICU/XML dependencies.
6. Keep Silo FFmpeg's NOTICE, license texts and exact-source manifest in the
   snap. Update README/store wording only when the new implementation is
   actually packaged. The server remains unmodified upstream source.

The source implementation follows this design. The published snap remains on
the previous FFmpeg stack until a validated build is released.

## Remaining validation before release

- Build and inspect the arm64 payload and run its native CPU checks.
- Run both tools' version commands in confinement. Verify the four Linux Silo
  filters and the existing encoders, decoders, muxers and filters are present.
- Repeat the installed CPU tone-map probe on additional machines.
- Exercise media probing with the adjacent `ffprobe` in confinement, and refresh from the
  existing snap to check that the effective stored FFmpeg path switches.
- Repeat Intel VA-API/QSV, AMD VA-API and NVIDIA NVENC/NVDEC tests. Exercise
  the new OpenCL/CUDA tone-map filters and CUDA text-subtitle burn-in as well
  as ordinary SDR encoding. Check driver compatibility and software fallback.
- Finally test sustained playback, seeking, subtitles and HDR through Silo.
  The previous AMD encode result does not validate this new FFmpeg stack.

Reference build:
[Silo FFmpeg Linux Dockerfile at silo4](https://github.com/Silo-Server/silo-ffmpeg/blob/89e3ef3b46637849337cc00bc8e61efff5362a32/docker/Dockerfile.release-trixie).
