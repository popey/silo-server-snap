# Snap Store presentation

Store copy and artwork for the community snap. Silo has granted written
permission, reported by Alan on 2026-12-03.

## Name and permission

The permission covers Alan Pope and collaborators added to the `silo-server`
Snap Store listing, including ongoing updates, the package name, community-snap
title and summary, embedded Silo name/artwork, the project icon and original
screenshots of the running web UI. It includes copyright permission for the
unmodified artwork and the standard hosting, distribution and listing rights
Canonical needs. It does not extend to forks or other stores.

Keep upstream Silo source unmodified. Packaging, launchers, confinement and
bundled dependencies are permitted; obtain prior agreement before distributing
Silo application patches under its branding. Retain the unofficial disclaimer,
packager credit and artwork NOTICE. Use the attribution:

> Silo and the Silo logo are trademarks of Silo Media L.L.C., used with permission.

Keep pre-1.0 `main` builds on edge. Reserve stable for stable tagged releases;
prerelease tags may use beta or candidate. Ask users reporting upstream
application bugs to mention that they are running the community snap, since
the application reports clean upstream build information.

The original request template is retained in
[permission-request.txt](permission-request.txt). Keep the approval correspondence
with the maintainer's records. Silo requested a brief acknowledgement confirming
these terms; the maintainer should reply directly.

## Listing

Display title: **Silo Server (community snap)**.

The summary and description are in [listing.md](listing.md) and match
`snap/snapcraft.yaml`. The copy identifies the maintainer, explains first-run
setup and media access, and describes edge-channel updates.

The store Issues link must point to
https://github.com/popey/silo-server-snap/issues (Alan reports this is updated).
Include https://github.com/popey/silo-server-snap under Source as well; the recipe
now lists both the packaging repository and upstream application source.

## Approved listing icon

The [brand page](https://siloserver.org/brand) supplies separate project and app
icons. Silo approved `silo-project-icon` for this listing. The app icon is
reserved for official apps and must not be used as this snap's listing icon.

| Asset | Upload-sized PNG | Original artwork |
| --- | --- | --- |
| Project icon, rounded with transparent corners | [512 px](assets/silo-project-icon-512.png) | [SVG](assets/silo-project-icon.svg), [1024 px PNG](assets/silo-project-icon.png) |
| App icon, reference only; not for this listing | [512 px](assets/silo-app-icon-512.png) | [SVG](assets/silo-app-icon.svg), [1024 px PNG](assets/silo-app-icon.png) |

The project icon has already been uploaded to the store. No `icon` field has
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
Silo approved taking our own web UI screenshots; it has no screenshot pack or
demo media to supply. The website's promotional layouts are not screenshots
of this snap.
