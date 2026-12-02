# Snap Store presentation

Local preparation for review. No store changes have been published from these
files. Written brand permission has not yet been obtained.

## Name and permission

Silo's [canonical trademark policy](https://github.com/Silo-Server/siloserver.org/blob/main/TRADEMARK.md)
requires written permission for app-store distribution under its name or logo.
The exception for official binaries does not clearly cover this independently
compiled snap. A community disclaimer does not grant that permission.

Send the draft in [permission-request.txt](permission-request.txt) to the
policy's contact, `trademark@siloserver.org`, and retain their response.
Request coverage for the package name, embedded artwork, listing icon and
ongoing updates. The draft has not been sent.

## Listing

Proposed display title: **Silo Server (community snap)**.

The summary and description are in [listing.md](listing.md) and match
`snap/snapcraft.yaml`. The copy identifies the maintainer, explains first-run
setup and media access, and describes edge-channel updates.

## Icon candidates

The [brand page](https://siloserver.org/brand) supplies separate project and app
icons. The project icon is intended for directories and integrations; the app
icon is reserved for the official app identity. Ask Silo which to use here.

| Candidate | Upload-sized PNG | Original artwork |
| --- | --- | --- |
| Project icon, rounded with transparent corners | [512 px](assets/silo-project-icon-512.png) | [SVG](assets/silo-project-icon.svg), [1024 px PNG](assets/silo-project-icon.png) |
| App icon, full square | [512 px](assets/silo-app-icon-512.png) | [SVG](assets/silo-app-icon.svg), [1024 px PNG](assets/silo-app-icon.png) |

These are review candidates, not approved snap identities. No `icon` field has
been added to the build recipe. Keep the supplied [NOTICE](assets/NOTICE.txt)
with the artwork; it has a separate copyright and is not AGPL-licensed.

Originals were retrieved on 2026-11-25 from
[Silo-Server/siloserver.org at ebe877e4](https://github.com/Silo-Server/siloserver.org/tree/ebe877e4f9204aee659a16bed2a00147a99cad62/public/brand).
The 512 px copies were rendered directly from those unmodified SVGs in Chromium
with transparent backgrounds. No colors, shapes or proportions were changed.
`assets/SHA256SUMS` records the local files.

The [Snap Store media guidance](https://forum.snapcraft.io/t/store-listing-and-branding/16397)
specifies square icons up to 512 px. Both prepared PNGs are below 256 kB.
Use the 512 px PNG for upload; keep the SVG and 1024 px PNG as masters.

## Screenshots

See [screenshots/README.md](screenshots/README.md) for the capture list. Library
screenshots need a signed-in session with suitable demonstration media.
The website's promotional layouts are not screenshots of this snap.
