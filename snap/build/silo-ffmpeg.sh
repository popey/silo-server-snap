#!/bin/bash
# Native core24 build of Silo's published overlay on its pinned FFmpeg base.
set -euo pipefail

overlay="$CRAFT_STAGE/usr/src/silo-ffmpeg-overlay"
# shellcheck disable=SC1091
source "$overlay/UPSTREAM.env"
[[ "$JELLYFIN_FFMPEG_TAG" == v8.1.3-2 ]]
[[ "$SILO_FFMPEG_VERSION" == 8.1.3-silo4 ]]
[[ "$(git rev-parse HEAD)" == 7250de8375a4959ac1c25c139ce9789fdac199fb ]]
[[ "$(cat "$overlay/revision")" == 89e3ef3b46637849337cc00bc8e61efff5362a32 ]]

if [[ ! -f .silo-quilt-applied ]]; then
    QUILT_PATCHES=debian/patches quilt push -a
    touch .silo-quilt-applied
fi
bash "$overlay/scripts/apply-overlay.sh" "$PWD"

export PATH="/usr/lib/llvm-18/bin:$PATH"
export PKG_CONFIG_PATH="$CRAFT_STAGE/opt/silo-ffmpeg/lib/pkgconfig:$CRAFT_STAGE/usr/lib/pkgconfig:$CRAFT_STAGE/usr/share/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$CRAFT_STAGE/opt/silo-ffmpeg/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
arch_flags=()
if [[ "$CRAFT_ARCH_BUILD_FOR" == amd64 ]]; then
    arch_flags+=(--enable-libvpl)
fi

./configure \
    --prefix=/opt/silo-ffmpeg \
    --extra-version="Silo-${SILO_FFMPEG_VERSION}" \
    --disable-doc --disable-ffplay --disable-debug \
    --enable-gpl --enable-version3 --enable-lto=auto \
    --enable-gmp --enable-gnutls --enable-chromaprint \
    --enable-opencl --enable-libdrm --enable-libxml2 \
    --enable-libass --enable-libfreetype --enable-libfribidi \
    --enable-libfontconfig --enable-libharfbuzz --enable-libbluray \
    --enable-libmp3lame --enable-libopus --enable-libtheora \
    --enable-libvorbis --enable-libopenmpt --enable-libdav1d \
    --enable-libsvtav1 --enable-libwebp --enable-libvpx \
    --enable-libx264 --enable-libx265 --enable-libzvbi \
    --enable-libzimg --enable-libshaderc --enable-libplacebo \
    --enable-vulkan --enable-vaapi --enable-ffnvcodec \
    --enable-cuda --enable-cuda-llvm --enable-cuvid --enable-nvdec --enable-nvenc \
    --extra-cflags="-I$CRAFT_STAGE/opt/silo-ffmpeg/include -I$CRAFT_STAGE/usr/include" \
    --extra-ldflags="-L$CRAFT_STAGE/opt/silo-ffmpeg/lib -Wl,-rpath,/opt/silo-ffmpeg/lib" \
    "${arch_flags[@]}"
make -j"${CRAFT_PARALLEL_BUILD_COUNT:-2}"
make DESTDIR="$CRAFT_PART_INSTALL" install

prefix="$CRAFT_PART_INSTALL/opt/silo-ffmpeg"
# Run the same FFmpeg-linked color-science unit suite as the upstream release.
export PKG_CONFIG_PATH="$prefix/lib/pkgconfig:$PKG_CONFIG_PATH"
read -r -a unit_libs <<< "$(pkg-config --static --libs libavutil)"
gcc -std=c11 -O2 -flto=auto -Wall -Wextra -Werror -DSILO_UNIT_WITH_FFMPEG \
    -I"$prefix/include" -I"$overlay/src/libavfilter" \
    "$overlay/src/libavfilter/silo_color.c" "$overlay/tests/test_silo_unit.c" \
    -L"$prefix/lib" -L"$CRAFT_STAGE/opt/silo-ffmpeg/lib" \
    "${unit_libs[@]}" -o ./test-silo-color
./test-silo-color

# Do not accept a successful compile with silently omitted Silo filters.
filters="$("$prefix/bin/ffmpeg" -hide_banner -filters)"
for filter in silo_tonemap silo_tonemap_cuda silo_tonemap_opencl silo_subtitles_cuda \
              tonemapx tonemap_cuda tonemap_opencl scale_opencl overlay_opencl \
              scale_cuda overlay_cuda subtitles zscale; do
    awk -v wanted="$filter" '$2 == wanted { found=1 } END { exit !found }' <<< "$filters"
done
"$prefix/bin/ffprobe" -hide_banner -version
# Software HDR conversion exercises the new filter without requiring a GPU.
"$prefix/bin/ffmpeg" -v error -nostdin -f lavfi -i testsrc2=s=318x180:d=0.1 \
    -vf 'format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc,silo_tonemap=tonemap=bt2390:w=160:h=-2' \
    -c:v libx264 -frames:v 3 -f null -
if "$prefix/bin/ffmpeg" -v error -nostdin -f lavfi -i testsrc2=s=320x180:d=0.1 \
    -vf 'format=yuv420p10le,silo_tonemap=w=-2:h=0' -f null -; then
    echo 'Silo tone mapper accepted an invalid output size' >&2
    exit 1
fi

doc="$prefix/share/licenses/silo-ffmpeg"
mkdir -p "$doc"
cp "$overlay/"{LICENSE.md,NOTICE,COPYING.GPLv3,COPYING.LGPLv2.1} "$doc/"
cp LICENSE.md "$doc/FFmpeg-LICENSE.md"
cp debian/copyright "$doc/jellyfin-ffmpeg.copyright"
{
    printf 'Silo FFmpeg %s, native Ubuntu Noble build (%s)\n' "$SILO_FFMPEG_VERSION" "$CRAFT_ARCH_BUILD_FOR"
    printf 'silo-ffmpeg https://github.com/Silo-Server/silo-ffmpeg %s\n' "$(cat "$overlay/revision")"
    printf 'jellyfin-ffmpeg %s %s %s\n' "$JELLYFIN_FFMPEG_REPO" "$JELLYFIN_FFMPEG_TAG" "$(git rev-parse HEAD)"
    printf 'Jellyfin Debian patch series followed by upstream scripts/apply-overlay.sh.\n'
    printf 'Build recipe: https://github.com/popey/silo-server-snap (snap/build/silo-ffmpeg.sh)\n'
    printf 'nv-codec-headers: n13.0.19.1; Vulkan-Headers: v1.4.355\n'
    printf 'See adjacent libplacebo and svt-av1 license/SOURCE directories.\n'
    printf '\nBuild environment packages:\n'
    dpkg-query -W -f='${Package} ${Version}\n' | sort
} > "$doc/SOURCE"

# Legacy paths remain useful for clients/settings referring to the old layout.
# The old package's two binaries are excluded from its stage set in the recipe.
legacy="$CRAFT_PART_INSTALL/usr/lib/jellyfin-ffmpeg"
mkdir -p "$legacy"
ln -s ../../../opt/silo-ffmpeg/bin/ffmpeg "$legacy/ffmpeg"
ln -s ../../../opt/silo-ffmpeg/bin/ffprobe "$legacy/ffprobe"
