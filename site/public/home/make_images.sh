#!/bin/bash
# Homepage pictures of the asFinger site, made from Jinqi's own photos and editor renders.
# Run on the Mac side (Linux shell of the connected folder). Every output is stripped of metadata.
set -e
A="$1"   # .../projects/asfinger/assets
O="$2"   # output folder (goes to site/public/home)
J="-strip -interlace Plane -sampling-factor 4:2:0 -quality 82"
mkdir -p "$O/use" "$O/family"
# real photos
convert "$A/pictures/IMG_2815.HEIC" -auto-orient -resize 1600x $J "$O/hero.jpg"
convert "$A/pictures/IMG_2813.HEIC" -auto-orient -resize 1200x $J "$O/real-arm.jpg"
convert "$A/pictures/IMG_2834.HEIC" -auto-orient -resize 1200x $J "$O/real-handheld.jpg"
convert "$A/pictures/IMG_2807.HEIC" -auto-orient -resize 1200x $J "$O/real-cube.jpg"
convert "$A/pictures/IMG_2827.HEIC" -auto-orient -resize 900x $J "$O/real-tip-skin.jpg"
convert "$A/pictures/IMG_2829.HEIC" -auto-orient -resize 900x $J "$O/real-eskin.jpg"
convert "$A/打印-真机.png" $J "$O/step-print.jpg"
convert "$A/切片-pad.png" $J "$O/step-slice.jpg"
# editor and generated models
convert "$A/editor_ui_lensside_wrist_clean_800x800_v8.png" -resize 1200x $J "$O/step-editor.jpg"
convert "$A/asset_view_same_angle_v9.png" -trim +repage -resize 900x900 -strip -quality 84 "$O/step-mesh.webp"
convert "$A/cad_view_same_angle_clean_v9.png" -trim +repage -resize 900x900 -strip -quality 84 "$O/step-cad.webp"
# the 18 photos of the showcase figure: 6 x 3 grid, white gutters found at these pixels
xs=(0 1337 2675 4013 5350 6688); xe=(1302 2640 3978 5316 6653 7991)
ys=(0 1336 2673); ye=(1301 2638 3974)
n=0
for r in 0 1 2; do for c in 0 1 2 3 4 5; do n=$((n+1))
  w=$((xe[c]-xs[c]+1)); h=$((ye[r]-ys[r]+1))
  convert "$A/261204-figures/6-showcase.png" -crop ${w}x${h}+${xs[c]}+${ys[r]} +repage -resize 720x720 $J "$O/use/$(printf %02d $n).jpg"
done; done
# family: renders with a transparent background
for f in B1_round B2_square B3_pad_bare B4_pad_tpu B5_pad_eskin D1_rebot D2_franka D3_ur5e D4_g1; do
  convert "$A/fig3_tiles/$f.png" -resize 640x640 -strip -quality 84 "$O/family/$f.webp"; done
convert "$A/fig3_tiles/extra_handheld_grip.png" -trim +repage -resize 640x640 -strip -quality 84 "$O/family/D0_handheld.webp"
for f in "$A"/tool_heads_8kinds/H*.png; do
  convert "$f" -resize 480x480 -strip -quality 84 "$O/family/$(basename "${f%.png}").webp"; done
# one recorded flip: top camera, wrist camera, fingertip pressure
convert "$A/261204-figures/4-flip_data_v3.png" -resize 1400x $J "$O/flip-data.jpg"
# two figures of the paper: the overview and what happened in each attempt on the real arm
convert "$A/261204-figures/1-d2l_v2.png" -resize 2000x $J "$O/paper-overview.jpg"
convert "$A/261204-figures/5-flip_result_v2.png" -resize 1600x -strip "$O/paper-outcomes.png"
