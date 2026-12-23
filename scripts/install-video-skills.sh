#!/usr/bin/env bash
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek
# SPDX-License-Identifier: MIT
# Клонирует 10 видео-скиллов из docs/video-skills.md в vendor/ (не коммитится).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p vendor
repos=(
  heygen-com/hyperframes
  OpenMontageInc/OpenMontage
  browser-use/video-use
  lemomo-ai/lemo-opuscar
  Vincentwei1021/video-shotcraft
  latent-spaces/brag
  zhouxiaoka/autoclip
  nexu-io/openmotion
  JuneYaooo/rea-video
  kajisho5/ffmpeg-skill
)
for r in "${repos[@]}"; do
  d="vendor/${r#*/}"
  if [ -d "$d" ]; then echo "есть: $d"; else git clone --depth 1 "https://github.com/$r.git" "$d"; fi
done
echo "Готово. Маршрутизация: docs/video-skills.md"
