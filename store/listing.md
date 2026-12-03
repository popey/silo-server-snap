# Snap Store copy

Store copy for the community snap; Silo name and project icon used with permission.

## Title

Silo Server (community snap)

## Summary

Stream your own media with Silo Server — community snap

## Description

Bring your media collection together on your own server. Silo provides a
web interface for browsing and streaming, with Jellyfin-compatible APIs
for supported clients.

This community-maintained snap is packaged by Alan Pope. It is not an
official build from Silo Media L.L.C.

Silo and the Silo logo are trademarks of Silo Media L.L.C., used with permission.

Getting started:

- Install with: sudo snap install silo-server --edge
- Open http://localhost:8090 on your server, or http://SERVER:8090 from
  another device on your LAN or Tailscale network, and create an account.
- To access media under /mnt or /media, run:
  sudo snap connect silo-server:removable-media
- Add your media folders in the web interface. The server also needs
  filesystem permission to read them.

Changing ports:

Silo uses port 8090 for the web interface, 8096 for its Jellyfin-compatible
API and 13378 for its Audiobookshelf-compatible API. All three ports must
be available, or the server may fail to start.

If Jellyfin already uses 8096, move only Silo's compatibility listener:
`sudo snap set silo-server jellyfin-port=8097`

To change all three listeners, for example:
`sudo snap set silo-server port=8091 jellyfin-port=8097 audiobookshelf-port=13379`

Choose distinct, unused ports between 1024 and 65535. Changes restart the
services automatically. In the second example, open http://SERVER:8091.
Replace SERVER with the server's hostname or IP address. Network access
also depends on your firewall and, when using Tailscale, its access rules.

PostgreSQL is included and starts automatically. You can also connect to
an external PostgreSQL server. Native amd64 and arm64 builds are available;
ARM64 requires a 64-bit operating system. Transcoding performance depends
on your hardware and media formats.

Hardware acceleration:

The snap includes Jellyfin FFmpeg and uses the mesa-2404 graphics provider.
Allow graphics-device access with: sudo snap connect silo-server:opengl
Intel and AMD use VA-API; Intel QSV and NVIDIA NVENC/NVDEC are also included.
NVIDIA requires a working NVIDIA driver on the host. GPU and codec support
varies; detection alone does not establish working hardware transcoding.

The edge channel builds upstream main and may contain breaking changes.
Back up your database, encryption key and server data before updating.

Setup, configuration and backups:
https://github.com/popey/silo-server-snap#readme

Report snap installation and packaging issues:
https://github.com/popey/silo-server-snap/issues

When reporting application bugs to upstream Silo, please mention that you
are using the community snap and include the output of snap list silo-server.
