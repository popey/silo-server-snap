# Silo Server snap

Community snap packaging for [Silo Server](https://github.com/Silo-Server/silo-server), a
self-hosted media server with a web interface and Jellyfin-compatible APIs.
Maintained by Alan Pope; this is not an official build from Silo Media L.L.C.

Silo and the Silo logo are trademarks of Silo Media L.L.C., used with permission.
That permission covers Alan Pope and collaborators on the `silo-server` Snap
Store listing and its ongoing updates; it does not extend to forks of this
packaging repository or distribution through other stores. Artwork retains its
separate [copyright and trademark notice](store/assets/NOTICE.txt).

The snap includes PostgreSQL 18 with pgvector, Silo FFmpeg 8, libvips and
Node.js 24. It runs with strict confinement on core24. The build recipe targets
amd64 and arm64.

## Install from the Snap Store

Install the development build from the edge channel:

```sh
sudo snap install silo-server --edge
sudo snap connect silo-server:removable-media
sudo snap connect silo-server:opengl
```

Open [http://localhost:8090](http://localhost:8090) and create your account.
PostgreSQL starts automatically; no separate database installation is needed.
For a remote server, use `http://SERVER:8090` with its hostname or IP address
on your LAN or Tailscale network. The web listener accepts connections on all
interfaces; your firewall and Tailscale access rules must permit the connection.

Edge builds track upstream `main` and may contain breaking changes. Back up your
data before updating. While Silo is pre-1.0, `main` builds stay on edge. Stable
is reserved for stable tagged upstream releases; prerelease tags may be
published to beta or candidate.

### ARM64 and Raspberry Pi

ARM64 builds require a 64-bit operating system with snapd; 32-bit Raspberry Pi OS
is not supported. On a Raspberry Pi, use clients that can play your media directly
to avoid video transcoding. ARM64 package availability does not imply Raspberry
Pi hardware acceleration: [Jellyfin has deprecated Raspberry Pi hardware
transcoding support](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/#raspberry-pi-hardware-acceleration-support-deprecation).

## Reporting problems

Report snap installation, updates, confinement and bundled dependency problems
to [this packaging repository's issue tracker](https://github.com/popey/silo-server-snap/issues).
If you report an application bug to upstream Silo, please explicitly mention
that you are using the **community snap** and include the version and revision
from `snap list silo-server`.

The snap builds unmodified upstream Silo source and reports clean upstream
build information, which does not identify the packaging on its own. Packaging,
launchers, confinement and bundled dependencies are maintained here. Shipping
Silo application patches under its branding requires prior agreement with Silo.

## Configuration

The web interface listens on port 8090. The compatibility listeners default to
ports 8096 (Jellyfin) and 13378 (Audiobookshelf). All three ports must be available.
If Jellyfin is already running on port 8096, Silo's compatibility listener will
conflict with it and shut down the whole Silo server. Move that listener:

```sh
sudo snap set silo-server jellyfin-port=8097
```

This leaves the Silo web interface on 8090 and the existing Jellyfin server on
8096. To change all three Silo ports, for example:

```sh
sudo snap set silo-server port=8091 jellyfin-port=8097 audiobookshelf-port=13379
```

Choose distinct, unused ports between 1024 and 65535. The configure hook restarts
the services automatically. After the second example, open `http://SERVER:8091`.

Check service status and logs with:

```sh
sudo snap services silo-server
sudo snap logs silo-server -n=100
```

## PostgreSQL

The default `database.mode=bundled` starts a dedicated cluster. It listens only
on a private Unix socket, uses peer authentication, and does not take host port
5432. PostgreSQL and backups use snapd's `_daemon_` account. Silo runs as
confined root to access graphics devices; peer authentication permits both
identities. The socket directory is restricted to `_daemon_` and group root.
As in
[Silo's omnibus image](https://github.com/Silo-Server/silo-server/blob/main/omnibus/rootfs/etc/s6-overlay/scripts/init-postgres),
the `silo` database role owns the dedicated cluster and can run migrations and
create extensions. The server starts after PostgreSQL is accepting connections.

To use an existing PostgreSQL server:

```sh
sudo snap set silo-server database.mode=external \
  database.url='postgresql://silo:URL_ENCODED_PASSWORD@db.example:5432/silo?sslmode=require'
```

Prepare the `silo` database and its owner first, install pgvector on that server,
and permit the required extension creation/migrations. PostgreSQL 18 matches
the bundled server and backup client. For verified TLS, use `sslmode=verify-full`
and an `sslrootcert` file readable by both confined root and `_daemon_`, for
example `/var/snap/silo-server/common/database-ca.crt` with mode 0644 (a public
CA certificate, not a private key). Keep it outside the root-only `silo/`
directory so backups can read it too. Avoid recording real passwords in shell
history. A successful configuration change restarts the services; external mode
leaves the bundled PostgreSQL stopped.

Switch back with:

```sh
sudo snap set silo-server database.mode=bundled
```

Switching selects a database; it does **not** copy or migrate data between them.
The previous bundled cluster is retained. A newly selected empty database runs
onboarding again. When connecting an existing Silo installation, restore its
original encryption key before starting against that database.

Redis and Meilisearch are not bundled. The integrated server can run without
Redis, but features such as Watch Party need it. An external Redis is optional:

```sh
sudo snap set silo-server redis.url='redis://127.0.0.1:6379'
```

## Media, state and backups

Put media under `/mnt`, `/media` or `/run/media` and connect `removable-media`.
The confined root service also needs filesystem read/traverse access (readable
media or an appropriate ACL). Confinement does not grant unrestricted access
to host files. Select those paths in Silo's library setup.
Paths such as `/srv/media` and arbitrary home directories are outside this snap's
interfaces; bind-mount them under `/mnt` if necessary. Graphics device access is
provided through the `opengl` interface.

Successful playback does not by itself establish hardware acceleration: media
may play directly or use software transcoding. GPU validation is tracked in
[the hardware test guide](tests/HARDWARE.md), including Intel, AMD and NVIDIA.

The main build recipe uses the `mesa-2404` graphics provider alongside Jellyfin's
GPU drivers and a native core24 build of Silo FFmpeg. Intel OpenCL is included
on amd64. These changes take effect in
store installations once a build of this recipe is released to their channel.
The provider is declared as a dependency. Check its connection with
`snap connections silo-server`; if it is missing, repair it with:

```sh
sudo snap install mesa-2404
sudo snap connect silo-server:gpu-2404 mesa-2404:gpu-2404
sudo snap connect silo-server:opengl
sudo snap restart silo-server
```

The provider is needed even for software-only operation. NVIDIA also requires
a working host NVIDIA driver; its matching libraries are exposed through snapd.
Use VA-API for AMD, VA-API or QSV for Intel, and NVENC/NVDEC for NVIDIA.
On machines with multiple GPUs, each test must select the appropriate device.
An onboarding detection message is not a successful encode/decode test.

Run diagnostics with the
same root identity and GPU environment as Silo:

```sh
sudo snap run silo-server.vainfo --display drm --device /dev/dri/renderD128
sudo snap run silo-server.clinfo -l
sudo snap run silo-server.gpu-smoke cpu-tonemap
sudo snap run silo-server.gpu-smoke vaapi /dev/dri/renderD128
```

Select the actual render node for your GPU. For Intel, also run
`sudo snap run silo-server.gpu-smoke qsv /dev/dri/renderD128` with its render
node; for NVIDIA, run `sudo snap run silo-server.gpu-smoke nvenc 0` with the
intended CUDA device index. These short synthetic encodes do not read library
media. The CPU probe exercises Silo's HDR tone mapper without graphics hardware.
AMD Vega M H.264 VA-API encoding passed with the earlier Jellyfin FFmpeg build;
the Silo FFmpeg stack needs its own hardware validation. See
[the hardware test guide](tests/HARDWARE.md) and
[the candidate test instructions](tests/GPU-CANDIDATE.md) for further checks.

Persistent files live in `/var/snap/silo-server/common/`:

| Path | Contents |
| --- | --- |
| `postgresql/data/` | Bundled PostgreSQL cluster |
| `silo/` | Artwork, plugins, caches, downloads and transcoding files |
| `secret-key` | Root-readable encryption master key, generated once at install |

The snap maps `/var/lib/silo` to its persistent `silo/` directory for upstream
defaults. `SNAP_COMMON` survives refreshes and reverts. Reverting the snap does
**not** roll back database migrations. PostgreSQL's major version is fixed at 18;
the launcher refuses incompatible clusters instead of replacing them.

Upgrading from the earlier `_daemon_` Silo service changes ownership of the
private `silo/` tree to root. Media symlinks are not followed; PostgreSQL data
and the encryption key are not migrated. Before reverting to an older snap
that runs Silo as `_daemon_`, run `sudo snap run silo-server.prepare-revert`.
This stops Silo and returns its private files to `_daemon_`; then install the
recovery snap or revert immediately. This does not undo database migrations.

Make a logical backup (works with either database mode):

```sh
sudo snap run silo-server.pg-dump --format=custom > silo.dump
```

The backup wrapper parses the configured URL with libpq and passes connection
fields in the child environment, keeping passwords out of command arguments.
It rejects connection options without an environment equivalent, such as
`sslpassword`, instead of silently ignoring them. The bundled socket and ordinary
external PostgreSQL URLs, including encoded credentials and multiple hosts, are
supported by the parser.

Back up `secret-key` separately and securely: the database dump cannot recover
encrypted credentials without it. Back up persistent Silo files too. Stop the
snap before taking a filesystem copy of the PostgreSQL cluster; use `pg_dump`
for a live database.

## Build from source

Install [Snapcraft](https://snapcraft.io/snapcraft) and configure
[LXD](https://documentation.ubuntu.com/lxd/latest/getting-started-cli/) before
building:

```sh
git clone https://github.com/popey/silo-server-snap.git
cd silo-server-snap
snapcraft --use-lxd
```

Builds run natively on their target architecture: use an amd64 host for amd64 or
an arm64 host for arm64. The Snapcraft build service can build both platforms
declared in `snap/snapcraft.yaml` on its corresponding builders.

There is no separate GPU-test recipe: the normal `snap/snapcraft.yaml` includes
GPU support, diagnostics and the data-ownership upgrade hook. Commit the whole
`snap/` directory together so the build service receives its launchers, hooks
and migration helper as well as the YAML. Store builds continue to use the
name `silo-server` and can be released to edge for hardware testing.

The recipe fetches upstream `main`, builds Silo and its embedded web interface,
and records the source commit in the snap version and
`usr/share/doc/silo-server/upstream-revision`. It uses the official PGDG and
Jellyfin apt repositories for runtime dependencies.

Silo FFmpeg is pinned separately to `8.1.3-silo4`, matching the upstream server's
integration. It is built natively from Silo's overlay and Jellyfin FFmpeg
`v8.1.3-2`, with libplacebo and SVT-AV1 dependencies suitable for core24. The
first build therefore takes longer. The build runs upstream's color tests and
a CPU HDR-conversion check, and refuses a binary missing the required Silo
filters. Source revisions and licenses are installed under
`/snap/silo-server/current/opt/silo-ffmpeg/share/licenses/`.

Both `ffmpeg` and `ffprobe` live under the stable `/opt/silo-ffmpeg/bin` layout
inside the snap. The launcher selects that path on startup, including after a
refresh. Diagnostic commands `silo-server.ffmpeg` and `silo-server.ffprobe`
use the same pair. The older Jellyfin paths remain aliases for compatibility;
Jellyfin's driver libraries and `vainfo` are retained.

Install the resulting local snap using its filename:

```sh
sudo snap install ./silo-server_<version>_<architecture>.snap --dangerous
sudo snap connect silo-server:removable-media
```

Replace `<version>` with the version printed by Snapcraft and `<architecture>`
with `amd64` or `arm64`. Snapcraft caches sources between builds; to fetch a newer
upstream commit, clean Silo's part:

```sh
snapcraft clean silo --use-lxd
snapcraft --use-lxd
```

## Development checks

With ShellCheck and Python 3 installed, run:

```sh
shellcheck -x snap/hooks/* snap/local/bin/* snap/local/lib/common.sh
shellcheck snap/build/silo-ffmpeg.sh
python3 -m unittest discover -s tests -v
node tests/test_migration.cjs
```

The tests exercise installation hooks, configuration, database selection and
launcher behaviour with simulated snapctl, privilege dropping and database
executables. Test an installed snap separately for confinement and playback.

For an extracted amd64 snap, `python3 tests/check_ffmpeg.py /path/to/extracted`
checks the executable dependencies against core24 and mesa-2404, then exercises
Silo's CPU tone mapper, H.264/HEVC/AV1 encoding and ffprobe. This runs outside confinement;
it does not establish GPU support. See [SILO-FFMPEG.md](tests/SILO-FFMPEG.md) for
the migration rationale and validation status.
