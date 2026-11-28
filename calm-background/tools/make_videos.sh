#!/bin/sh
# Rebuild src/videos/ from the original downloads listed in src/CREDITS.md.
# Usage: tools/make_videos.sh FOLDER_WITH_ORIGINALS
# The folder needs ocean.ogv, plains.webm, meadow.ogv and stars.webm.
# Each clip's start is cross-faded into its end, so it loops without a jump.
set -e
SRC=$1
OUT=$(cd "$(dirname "$0")/../src/videos" && pwd)

# loop NAME FILE START LENGTH FADE FPS CRF
loop() {
    offset=$(echo "$4 - 2 * $5" | bc)
    ffmpeg -loglevel error -y -ss "$3" -t "$4" -i "$SRC/$2" -filter_complex \
        "[0:v:0]setpts=PTS-STARTPTS,fps=$6,scale=960:540,setsar=1,format=yuv420p,split[a][b];
         [a]trim=start=$5,setpts=PTS-STARTPTS,fps=$6[main];
         [b]trim=duration=$5,setpts=PTS-STARTPTS,fps=$6[head];
         [main][head]xfade=transition=fade:duration=$5:offset=$offset[v]" \
        -map "[v]" -an -c:v libvpx-vp9 -crf "$7" -b:v 0 -row-mt 1 -deadline good \
        -cpu-used 2 "$OUT/$1.webm"
    echo "$OUT/$1.webm"
}

loop ocean  ocean.ogv    1 17.5 2   25         37
loop plains plains.webm  2 22   2   30000/1001 37
loop meadow meadow.ogv   1 18   1.5 24         37
loop stars  stars.webm   0 14.1 1.5 24000/1001 34
