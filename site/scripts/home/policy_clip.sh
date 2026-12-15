#!/usr/bin/env bash
# A short piece of a phone video of the policy on the real arm, for the landing page: no sound, 1280 x 720, no metadata.
#   policy_clip.sh <video from the phone> <site/public/home> [start in s] [length in s]
# The phone records HLG (BT.2020, 10 bit); the filter chain turns it into BT.709 so that browsers show the colours right.
set -euo pipefail
V="$1"; O="$2"; SS="${3:-14.5}"; T="${4:-16}"
ffmpeg -v error -y -ss "$SS" -t "$T" -i "$V" -an \
  -vf "zscale=tin=arib-std-b67:min=bt2020nc:pin=bt2020:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable,zscale=t=bt709:m=bt709:r=tv,scale=1280:720:flags=lanczos,format=yuv420p" \
  -c:v libx264 -preset slow -crf 27 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -movflags +faststart -map_metadata -1 -map_chapters -1 -fflags +bitexact -flags:v +bitexact "$O/policy-flip.mp4"
# the poster: the frame 3.5 s into the clip
TMP="$(mktemp -d)"
ffmpeg -v error -y -ss 3.5 -i "$O/policy-flip.mp4" -frames:v 1 "$TMP/poster.png"
convert "$TMP/poster.png" -strip -quality 82 "$O/policy-flip-poster.jpg"
