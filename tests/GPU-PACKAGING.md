# GPU packaging research and candidate plan

For the 2026-12-09 investigation of upstream's switch to Silo FFmpeg, see
[SILO-FFMPEG.md](SILO-FFMPEG.md). It records the integration commits, the
Trixie binary compatibility check and the proposed core24 migration.

Research date: 2026-11-27. The research below informed the implementation now
in the recipe; see [GPU-CANDIDATE.md](GPU-CANDIDATE.md) for test and rollback
instructions. The offline audit describes the previous recovery build, not
proof that GPU transcoding works in the new candidate.

Implementation adds the GPU extension, shared diagnostics, amd64 Intel OpenCL,
confined-root Silo, private-data ownership migration and rollback preparation.
PostgreSQL/backups retain `_daemon_`; the socket directory admits group root
and peer authentication maps both identities. PostgreSQL retains private
ICU/XML libraries because it does not use the graphics provider wrapper.

## Recommendation

Keep strict confinement and the Jellyfin FFmpeg stack. Follow the community
Jellyfin snap's pattern: the standalone `gpu` extension, `opengl` for device
access, and Jellyfin's private libraries alongside the graphics provider.
Use host-matched NVIDIA libraries exposed by snapd. Test a confined-root Silo daemon,
leaving PostgreSQL unprivileged. Handle that identity change and existing data
as a separate migration before distributing a candidate to existing users.

Do not restore `setpriv --groups`: the installed seccomp policy permits clearing
groups but rejects assigning arbitrary host GIDs. Adding a graphics content
plug alone does not fix Unix device permissions for `_daemon_`.

## What other snaps do

- [IsaacJT's Jellyfin snap](https://github.com/IsaacJT/jellyfin-snap/blob/049b230a165b498767e5fdc7b614527c82d91c6e/snap/snapcraft.yaml)
  is the closest reference. Its service and `ffmpeg`, `vainfo` and `clinfo`
  diagnostic commands use `extensions: [gpu]` and `opengl`. It retains Jellyfin's
  private FFmpeg libraries, prioritizes them in library/VA-API search paths,
  and preserves incoming search paths. Its
  [launcher](https://github.com/IsaacJT/jellyfin-snap/blob/049b230a165b498767e5fdc7b614527c82d91c6e/scripts/jellyfin.sh)
  runs as confined root, without a privilege drop or supplementary-group changes.
  This is evidence of an intentional hardware-acceleration design, not proof
  that every GPU or codec works.
- Its [Intel acceleration fix](https://github.com/IsaacJT/jellyfin-snap/commit/127f6417e87fe231068413b0856294d156c9e73f)
  adds a layout for `/usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/intel-opencl`, alongside
  `/etc/OpenCL`: the ICD uses an absolute library path, so setting
  `LD_LIBRARY_PATH` alone was insufficient. Its former core24 recipe explicitly
  staged `intel-opencl-icd` on amd64. This directly addresses our missing Intel
  OpenCL runtime and provides a layout pattern to test.
- Current Jellyfin packaging uses core26 and FFmpeg 7. We can retain core24 and
  FFmpeg 8: the [GPU extension](https://ubuntu.com/docs/snapcraft/9/reference/extensions/gpu-extension/)
  supports core24 and selects `gpu-2404` with the `mesa-2404` provider. It does
  not require a desktop extension. Do not copy unrelated firewall permissions,
  old AMD repositories or obsolete ROCm environment settings.
- [VLC](https://github.com/videolan/vlc/blob/master/extras/package/snap/snapcraft.yaml)
  currently uses `kde-neon-6`. It is a desktop app with desktop-user access;
  copying its full desktop extension into a headless media service is unnecessary.
- [Ollama](https://github.com/mz2/ollama-snap/blob/main/snap/snapcraft.yaml)
  is another daemon example: `opengl`, an explicit
  `/var/lib/snapd/lib/gl` library path, and no privilege drop in its launcher.
  It demonstrates GPU access packaging, not that video codecs work.
- Canonical's [gpu-2404 provider wrapper](https://github.com/canonical/mesa-2404/blob/main/scripts/bin/gpu-2404-provider-wrapper.in)
  configures driver discovery and restores snapd's NVIDIA paths when absent.
  Its [consumer wrapper](https://github.com/canonical/gpu-snap/blob/main/bin/gpu-2404-wrapper)
  exits if the content interface is disconnected. Making that wrapper mandatory
  would also make software-only Silo startup depend on the graphics provider.

The Jellyfin example changes the initial recommendation: prefer its standalone
GPU-extension approach for the candidate, rather than maintaining only manual
driver paths. Retain Jellyfin's matched private libraries and drivers: its
FFmpeg has an ELF RPATH of `/usr/lib/jellyfin-ffmpeg/lib`, already backed by a
snap layout. Inspect the final prime tree and runtime library resolution after
the extension's cleanup step. Linter exclusions do not prevent cleanup.
Validate provider installation/connection and startup on a machine without a
GPU; a disconnected content provider is different from absent GPU hardware.

Local configuration check: added `extensions: [gpu]` only to the Silo app in
a temporary copy of the current recipe. `snapcraft expand-extensions` exited
successfully and produced the `gpu-2404` content plug, `mesa-2404` default
provider, command-chain wrapper, layouts and cleanup part. This verifies
extension expansion with our installed Snapcraft, not a build or runtime test.
That check preceded the implementation; it was not a runtime test.

## Backend choices

| Vendor | Initial target | Userspace requirement |
| --- | --- | --- |
| Intel | QSV, with VA-API fallback | iHD/i965, MediaSDK/oneVPL; Intel OpenCL for Silo's HDR path |
| AMD | VA-API decode/encode | Mesa RadeonSI; host amdgpu driver and firmware |
| NVIDIA | NVDEC/CUDA decode, NVENC encode | Host-matched CUDA driver, encode and decode libraries |

[Jellyfin recommends VA-API on AMD/Linux](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/amd/).
AMF is not the initial target; adding ROCm or a full CUDA development toolkit is
not necessary for the baseline decode/encode tests. Some GPU models lack video
encoders, so record exact PCI IDs when the office machine becomes available.

For NVIDIA, verify `libcuda.so.1`, `libnvidia-encode.so.1` and `libnvcuvid.so.1`
are visible and match the host kernel driver. The host may need its driver's
encode/decode packages in addition to a functioning desktop. Do not bundle a
fixed proprietary driver version into the snap. Check the actual FFmpeg API
requirement on the machine; a generic driver-version number is not sufficient.
See [Jellyfin's NVIDIA guidance](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/)
and [snapd's opengl interface implementation](https://github.com/canonical/snapd/blob/master/interfaces/builtin/opengl.go).

## Offline audit of the existing amd64 snap

Inspected `/snap/silo-server/current`, upstream version
`0+git.20261123.59a7981c`. FFmpeg capability listings were run with core24's
loader and the snap's libraries, outside snap confinement. They verify compiled
features only; this environment exposes no GPU.

- Intel `iHD`/`i965` and AMD `radeonsi` drivers are present in
  `usr/lib/jellyfin-ffmpeg/lib/dri`. The recovery recipe points there correctly.
- MediaSDK and oneVPL runtimes are present. H.264/HEVC encoders for QSV, VA-API
  and NVENC are listed. CUDA, VA-API, QSV, OpenCL and Vulkan are compiled in.
- CUDA/VA-API/QSV scaling and CUDA/OpenCL/VA-API tone-map filters are listed.
- Our `LD_LIBRARY_PATH` definition omits `/var/lib/snapd/lib/gl`. Preserve incoming
  paths and verify the provider wrapper exposes that NVIDIA path at runtime.
  If snapd does not expose a required NVIDIA library on the target distribution,
  investigate that mapping instead of copying arbitrary host library trees.
- The OpenCL loader exists, but no Intel OpenCL runtime or `.icd` file was found.
  A candidate amd64 part should stage `intel-opencl-icd`, expose `/etc/OpenCL`
  and its absolute Intel runtime path through layouts, following the Jellyfin
  fix above. Keep any provider-supplied ICD discovery working too. Verify the
  runtime and its ICD library path under confinement. The available Noble package is
  `23.43.27642.40-1ubuntu3`; check hardware coverage separately for the J4105
  and newer Intel GPUs. Do not add this amd64-only package to arm64 builds.
- Intel/Radeon Vulkan ICDs and their libraries exist in Jellyfin's private tree.
  If testing Vulkan, add `$SNAP/usr/lib/jellyfin-ffmpeg/share` to `XDG_DATA_DIRS`
  while preserving existing entries, so its `vulkan/icd.d` directory is found.
  Do not globally force a Radeon-only ICD on the mixed AMD/NVIDIA host.

## HDR is a separate acceptance test

The inspected [Silo revision](https://github.com/Silo-Server/silo-server/blob/59a7981c/internal/tonemap/probe.go)
chooses Intel OpenCL, NVIDIA CUDA, and non-Intel VA-API tone mapping.
Its [VA-API vendor selection](https://github.com/Silo-Server/silo-server/blob/59a7981c/internal/tonemap/vaapi_vendor.go)
does not select Jellyfin's recommended AMD Vulkan/libplacebo pipeline.
Installing Vulkan libraries alone therefore will not enable that pipeline in
this Silo revision. AMD HDR may need an upstream change if its actual VA-API
tone-mapping probe fails.

Also, [software tone mapping in Silo](https://github.com/Silo-Server/silo-server/blob/59a7981c/internal/playback/transcode.go)
forces software decode/encode in this revision. Thus fixing basic GPU access
may improve SDR playback while the HDR title tested on Rebecca still stutters.
Recheck these choices when updating upstream; they are not permanent claims
about Silo. Separate H.264 SDR, HEVC SDR, HDR10 and Dolby Vision tests.

## Implementation sequence and remaining acceptance checks

1. Prepare and test the confined-root Silo identity change without needing a
   GPU. Cover new installation, existing files, restart and refresh. Existing
   Silo data belongs to `_daemon_`, often with mode 0700/0600; confined root is
   not automatically allowed to override those permissions. Preserve the key
   and provide an explicit rollback path for ownership changes.
2. Keep PostgreSQL and pg-dump as `_daemon_`. A root Silo client needs both
   access to the private socket directory (0700 in the recovery build) and a peer map entry
   for root. Keep the socket private, preserve the existing `_daemon_` mapping
   for backups, and keep TCP disabled. Test external PostgreSQL mode too.
3. Add `extensions: [gpu]` to Silo and diagnostic apps, preserving private
   FFmpeg paths and incoming library paths. Add the amd64 Intel OpenCL runtime
   and layouts; verify architecture-specific layout targets on arm64 too.
   Test library/ICD discovery and provider connection inside confinement.
   Keep software startup working with no GPU. Diagnostic commands should use
   the same wrapper and environment as the service, as Jellyfin's snap does.
4. Produce an explicitly labelled candidate with a recorded source commit;
   keep the recovery build available. Run real device probes on Rebecca, then
   validate each GPU independently on the office machine.
5. Force Silo transcoding, check its selected device/encoder and host GPU video
   engines, and test sustained playback, seeking, HDR and subtitle burn-in.

Silo's [auto preference](https://github.com/Silo-Server/silo-server/blob/59a7981c/internal/playback/gpudetect.go)
is NVENC, then QSV, then VA-API. An automatic success on the office machine may
therefore exercise only NVIDIA. Map render nodes to PCI vendor/device IDs and
test AMD's node explicitly. Do not assume `renderD128` means AMD or Intel.

## Prepared device probes

[`gpu-smoke.sh`](gpu-smoke.sh) inventories the actual binary and can perform
bounded synthetic encoding without reading media or touching the database.
Copy it into the snap's writable area on a test host:

```sh
sudo install -m 0755 tests/gpu-smoke.sh /var/snap/silo-server/common/gpu-smoke.sh
sudo snap run --shell silo-server
```

Inside that shell, use the actual device paths/indexes from inventory:

```sh
bash "$SNAP_COMMON/gpu-smoke.sh" inventory
bash "$SNAP_COMMON/gpu-smoke.sh" --candidate-env vaapi /dev/dri/renderD128
bash "$SNAP_COMMON/gpu-smoke.sh" --candidate-env qsv /dev/dri/renderD128
bash "$SNAP_COMMON/gpu-smoke.sh" --candidate-env nvenc 0
bash "$SNAP_COMMON/gpu-smoke.sh" --candidate-env opencl /dev/dri/renderD128
```

Run QSV/OpenCL on Intel, VA-API on Intel or AMD, and NVENC on NVIDIA. These are
explicit tests, not startup hooks. The candidate environment affects only the
probe process. It does not install the missing OpenCL runtime. A root probe
pass does not fix or validate the recovery daemon running as `_daemon_`.
Synthetic encoding also does not establish hardware decoding or HDR support;
finish with the real Silo acceptance matrix in [HARDWARE.md](HARDWARE.md).
