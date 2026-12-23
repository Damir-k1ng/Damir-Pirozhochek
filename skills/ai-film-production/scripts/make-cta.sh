#!/usr/bin/env bash
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek
# SPDX-License-Identifier: MIT
# Плашка «Подписаться» -> «Вы подписаны» с вашим никнеймом, прозрачный фон (ProRes 4444).
# Использование: bash scripts/make-cta.sh ваш.никнейм [подпись] [секунды]
# Пример:        bash scripts/make-cta.sh king.traff Instagram 5
set -euo pipefail
nick="${1:-}"
if [ -z "$nick" ]; then read -rp "Введите свой никнейм Instagram: " nick; fi
nick="${nick#@}"; nick="$(echo "$nick" | tr '[:upper:]' '[:lower:]')"
name="${2:-Instagram}"; secs="${3:-5}"
cd "$(dirname "$0")/../templates/remotion-reels"
[ -d node_modules ] || npm install
mkdir -p public/fonts out && cp ../../assets/fonts/*.ttf public/fonts/
python3 -c 'import json,sys; json.dump({"username":sys.argv[1],"name":sys.argv[2],"seconds":float(sys.argv[3]),"clickAt":1.8},open("out/cta.props.json","w"),ensure_ascii=False)' "$nick" "$name" "$secs"
extra=(); [ -x /usr/bin/google-chrome ] && extra=(--browser-executable=/usr/bin/google-chrome)
npx remotion render FollowCta "out/follow-cta-$nick.mov" --props=./out/cta.props.json \
  --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png "${extra[@]}"
echo "Готово: $PWD/out/follow-cta-$nick.mov"
echo "Наложить на ролик с 23.5 с:  ffmpeg -i reels.mp4 -itsoffset 23.5 -i '$PWD/out/follow-cta-$nick.mov' -filter_complex \"[1:v]format=yuva420p[k];[0:v][k]overlay=0:60:eof_action=pass:format=auto\" -c:a copy out.mp4"
