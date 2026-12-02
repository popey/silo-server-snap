# Installed-snap hardware validation

The [GPU packaging research and candidate plan](GPU-PACKAGING.md) records the
2026-11-27 comparison with Jellyfin, VLC, Ollama and Canonical's graphics helpers, the
missing userspace pieces, and runnable probes for the eventual test machines.

Test the installed, strictly confined snap on physical machines. Passing unit
tests or listing FFmpeg encoders is not evidence of working GPU acceleration.
Run probes with the same identity and environment as the Silo service. The new
[GPU candidate](GPU-CANDIDATE.md) runs Silo as confined root. The recovery build
runs it as `_daemon_`, so root probes do not validate that older service.

## Current evidence

| Machine / GPU | Evidence | Status |
| --- | --- | --- |
| rebecca / Intel Celeron J4105 | Library, metadata, video and Tailscale working; confined root `vainfo` loads Intel iHD 26.3.5 and lists H.264/HEVC encode capabilities | Snap revision 7: `_daemon_` cannot open renderD128, even with corrected driver path. Attempted supplementary-group fix rejected by snapd and withdrawn; encoding not yet verified |
| AMD Radeon RX Vega M GH / hostname not recorded | User-supplied log, 2026-12-02, candidate x1: `radeonsi` Mesa 26.0.8, kernel 6.8.0-149-generic, renderD128; confined-root FFmpeg encoded 60 synthetic 640×360 H.264 High frames with `h264_vaapi`, exit 0 | Synthetic H.264 hardware encoding passed. Hardware decoding, HEVC encoding, HDR and Silo playback remain unverified. Used external timeout to bypass the candidate's diagnostic-wrapper failure |
| NVIDIA / test machine, model not recorded | User confirms NVIDIA is present; onboarding reports NVIDIA NVENC, 2026-12-02 | Detection reported; NVENC encoding and NVDEC decoding remain unverified. The separate successful VA-API probe selected the AMD GPU |

The media report does not establish audiobook or ebook playback, or whether
the tested video used direct play, remuxing, software encoding or GPU encoding.

The [J4105 specifications](https://www.intel.com/content/www/us/en/products/sku/128989/intel-celeron-j4105-processor-4m-cache-up-to-2-50-ghz/specifications.html)
list UHD Graphics 600 and Quick Sync. Investigate detection rather than assuming
the CPU lacks a usable GPU.

## Packaging findings, 2026-11-25

- The inspected amd64 snap, `0+git.20261123.59a7981c`, contains Intel `iHD` and
  `i965`, plus AMD `radeonsi`, under `usr/lib/jellyfin-ffmpeg/lib/dri`.
  The recipe incorrectly pointed `LIBVA_DRIVERS_PATH` at the architecture's
  system `dri` directory. The recipe now points to the bundled drivers. This
  change still needs a rebuilt snap and a real GPU test.
- Rebecca's revision 7 probes could open `/dev/dri/renderD128` as confined root
  but not as `_daemon_` with cleared groups. An attempted launcher change added
  device GIDs with `setpriv --groups`; Rebecca rejected this with
  `setgroups failed: Operation not permitted`, preventing Silo from starting.
  That change was withdrawn in the recovery build. The new GPU candidate
  keeps Silo as confined root and still clears groups for PostgreSQL/backups.
- Snapd's generated seccomp policy allows `setgroups 0 -`, not arbitrary
  supplementary groups. The former mocks accepted a call that confinement
  rejects; they now reject that call. Packaging tests remain simulation tests,
  not proof that a GPU works inside the installed snap.
- NVIDIA additionally needs working host kernel drivers and matching userspace
  libraries visible inside the snap. The VA-API driver-path fix does not
  establish NVIDIA support.
- The local execution environment exposes no `/dev/dri`. SSH authentication
  to rebecca was unavailable; Rebecca's `vainfo` results were supplied by the
  user. They establish driver initialization and reported capabilities, not
  successful hardware encoding or Silo GPU playback.

## Collect on each test host

```sh
snap list silo-server
snap connections silo-server
uname -r
lspci -nnk | grep -A3 -E 'VGA|3D|Display'
ls -ln /dev/dri /dev/nvidia* 2>/dev/null
sudo snap logs silo-server.silo-server -n=100
pid=$(systemctl show -p MainPID --value snap.silo-server.silo-server.service)
if [ "$pid" != 0 ]; then
    sudo grep -E '^(Uid|Gid|Groups):' "/proc/$pid/status"
fi
```

For NVIDIA, also record `nvidia-smi`. If `opengl` is disconnected, connect it
with `sudo snap connect silo-server:opengl` and restart Silo before retesting.
Collect confinement denials from the host journal if device access fails.

## Historical recovery and candidate implementation

These instructions apply to the old supplementary-group build only. For the
new root-service candidate, use [prepare-revert first](GPU-CANDIDATE.md).

For a machine running the broken supplementary-group build, return to the
previous installed revision with `sudo snap revert silo-server`, then check
`snap services silo-server`. The recorded failure happens before the Silo
binary runs, so that launcher change does not itself apply database migrations.

Do not repeat the `setpriv --groups` diagnostic: snapd rejects it too.
The recovery build retains the corrected VA-API driver path, but GPU access
for that unprivileged daemon remains unresolved.

Existing implementations provide useful comparisons:

- [VLC's recipe](https://github.com/videolan/vlc/blob/master/extras/package/snap/snapcraft.yaml)
  uses the `kde-neon-6` desktop extension. It does not implement our supplementary
  group workaround. A desktop process starts with the desktop user's access.
- [Ollama's recipe](https://github.com/mz2/ollama-snap/blob/main/snap/snapcraft.yaml)
  provides a GPU daemon with `opengl`; its launcher does not drop to a system
  user. It uses the normal confined-root daemon identity.
- [Snapd's seccomp template](https://github.com/canonical/snapd/blob/master/interfaces/seccomp/template.go)
  explains the restricted credential-changing calls. The installed Silo policy
  was also inspected and contains the zero-length `setgroups` allowance.

The new candidate implements the confined-root service, ownership migration,
root PostgreSQL peer mapping and rollback preparation. It follows the
[Jellyfin snap](https://github.com/IsaacJT/jellyfin-snap/blob/main/snap/snapcraft.yaml)
with the GPU extension, private FFmpeg libraries and Intel OpenCL layouts.
Physical GPU testing is still required; see [GPU-CANDIDATE.md](GPU-CANDIDATE.md).

## Acceptance matrix

| Hardware | Paths to exercise |
| --- | --- |
| Intel J4105 and a newer Intel GPU when available | QSV and VA-API; H.264 and supported HEVC profiles |
| AMD with video encoding support | VA-API; H.264 and supported HEVC profiles |
| NVIDIA with NVENC support | CUDA/NVENC; H.264 and supported HEVC profiles |

For each applicable backend:

1. Run a short synthetic hardware encode inside confinement as the service
   user. Record command, exit status and stderr. Unsupported codecs are marked
   unsupported, not treated as a failure of a different supported codec.
2. Play a known sample through Silo and select a lower resolution/bitrate that
   forces video transcoding. Confirm the Silo/FFmpeg logs name the expected
   hardware encoder and monitor the GPU's video engine on the host. Direct
   play or successful software fallback does not count as a hardware pass.
3. Check seeking, subtitles and sustained playback. Exercise HDR tone mapping
   separately on hardware and media for which it is supported.
4. Restart the service and verify GPU detection and transcoding still work.
   Test software fallback separately with acceleration disabled through Silo.

Record snap revision, GPU PCI ID, kernel/driver versions, device ownership,
service groups, input codecs, selected playback quality and relevant logs.
Keep credentials and private library details out of committed evidence.

Reference paths and requirements: Jellyfin's
[Intel](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/intel/),
[AMD](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/amd/) and
[NVIDIA](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/)
documentation. These describe the bundled FFmpeg stack; successful validation
must still happen through Silo and the snap's confinement.
