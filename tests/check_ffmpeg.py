#!/usr/bin/env python3
"""Check an extracted amd64 snap's FFmpeg using only its declared runtimes.

This runs outside confinement and needs no GPU. It verifies ELF dependencies,
filter presence, CPU HDR conversion, H.264 encoding and the matching ffprobe.
It does not validate snap interfaces or hardware acceleration.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="extracted amd64 snap")
    parser.add_argument("--base", type=Path, default=Path("/snap/core24/current"))
    parser.add_argument("--provider", type=Path, default=Path("/snap/mesa-2404/current"))
    args = parser.parse_args()
    root = args.root.resolve()
    triplet = "x86_64-linux-gnu"
    paths = [root / "opt/silo-ffmpeg/lib", root / "usr/lib/jellyfin-ffmpeg/lib",
             root / "usr/lib" / triplet, root / "usr/lib", root / "lib" / triplet,
             root / "usr/lib/postgresql-runtime", args.provider / "usr/lib" / triplet,
             args.provider / "usr/lib" / triplet / "dri",
             args.base / "usr/lib" / triplet, args.base / "lib" / triplet]
    loader = args.base / "usr/lib" / triplet / "ld-linux-x86-64.so.2"
    prefix = root / "opt/silo-ffmpeg"

    for tool in ("ffmpeg", "ffprobe"):
        pending = [prefix / "bin" / tool]
        seen = set()
        missing = set()
        while pending:
            path = pending.pop().resolve()
            if path in seen:
                continue
            seen.add(path)
            dynamic = subprocess.check_output(["readelf", "-d", path], text=True)
            for name in re.findall(r"\(NEEDED\).*\[(.*?)\]", dynamic):
                match = next((directory / name for directory in paths
                              if (directory / name).is_file()), None)
                if match is None:
                    missing.add(name)
                else:
                    pending.append(match)
        if missing:
            raise RuntimeError(f"{tool}: missing dependencies: {sorted(missing)}")
        print(f"PASS: {tool} dependency closure ({len(seen)} ELF files)")

    def run(tool, *options, success=True):
        result = subprocess.run([str(loader), "--library-path", ":".join(map(str, paths)),
                                 str(prefix / "bin" / tool), *options],
                                text=True, capture_output=True, timeout=60)
        if (result.returncode == 0) != success:
            raise RuntimeError(f"{tool} exited {result.returncode}: {result.stderr}")
        return result

    for tool in ("ffmpeg", "ffprobe"):
        version = run(tool, "-hide_banner", "-version").stdout.splitlines()[0]
        if "Silo-8.1.3-silo4" not in version:
            raise RuntimeError(f"Wrong {tool} version: {version}")
        print("PASS:", version)

    filters = run("ffmpeg", "-hide_banner", "-filters").stdout
    names = {fields[1] for line in filters.splitlines()
             if len(fields := line.split()) >= 3 and "->" in fields[2]}
    required = {"silo_tonemap", "silo_tonemap_cuda", "silo_tonemap_opencl",
                "silo_subtitles_cuda", "tonemapx", "tonemap_cuda", "tonemap_opencl",
                "scale_cuda", "scale_opencl", "overlay_cuda", "overlay_opencl",
                "subtitles", "zscale"}
    if required - names:
        raise RuntimeError(f"Missing filters: {sorted(required - names)}")
    print("PASS: Silo and existing Linux filters")

    with tempfile.TemporaryDirectory(prefix="silo-ffmpeg-check-") as directory:
        output = str(Path(directory) / "sdr.mp4")
        run("ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
            "testsrc2=size=318x180:rate=30", "-vf",
            "format=yuv420p10le,setparams=color_primaries=bt2020:"
            "color_trc=smpte2084:colorspace=bt2020nc,"
            "silo_tonemap=tonemap=bt2390:w=160:h=-2",
            "-c:v", "libx264", "-frames:v", "6", "-y", output)
        metadata = json.loads(run("ffprobe", "-v", "error", "-count_frames",
                                  "-show_streams", "-of", "json", output).stdout)
        stream = metadata["streams"][0]
        expected = {"codec_name": "h264", "width": 160, "nb_read_frames": "6",
                    "pix_fmt": "yuv420p", "color_primaries": "bt709",
                    "color_transfer": "bt709", "color_space": "bt709"}
        for key, value in expected.items():
            if stream.get(key) != value:
                raise RuntimeError(f"Incorrect {key}: {stream.get(key)!r}; expected {value!r}")
        print("PASS: CPU Silo HDR conversion, fused resize, H.264 encode and ffprobe")
    # These two libraries differ from the upstream Trixie binary's runtime.
    # Exercise their APIs as well as checking that their SONAMEs can be loaded.
    for codec, options in (
        ("libx265", ["-preset", "ultrafast", "-x265-params", "pools=none:frame-threads=1"]),
        ("libsvtav1", ["-preset", "12", "-svtav1-params", "lp=2"]),
    ):
        run("ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
            "testsrc2=size=64x64:rate=1", "-c:v", codec, *options,
            "-frames:v", "1", "-an", "-f", "null", "-")
        print(f"PASS: native {codec} encoder")
    run("ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
        "testsrc2=size=320x180:duration=0.1", "-vf",
        "format=yuv420p10le,silo_tonemap=w=-2:h=0", "-f", "null", "-", success=False)
    print("PASS: invalid tone-map dimensions rejected")
    print("Outside-confinement CPU checks passed; installed-snap and GPU tests remain separate.")


if __name__ == "__main__":
    main()
