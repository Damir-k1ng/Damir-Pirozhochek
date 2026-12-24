#!/usr/bin/env bash
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
# Собирает видеоредактор: берёт Timeline Studio (MIT) на закреплённом коммите, накладывает
# наши файлы и правки и складывает готовые страницы в папку. Нужны git и Node.js 22.
#   bash editor/build.sh [папка]          полная версия
#   bash editor/build.sh --lite [папка]   без нейросетей, работает с любого адреса
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
lite=0
if [ "${1:-}" = "--lite" ]; then lite=1; shift; fi
mkdir -p "${1:-$here/../dist/editor}"
out="$(cd "${1:-$here/../dist/editor}" && pwd)"
if [ -n "$(ls -A "$out")" ] && [ ! -f "$out/pirozhochek-editor.json" ]; then
  echo "Папка $out не пустая, и в ней не редактор. Укажите другую." >&2
  exit 1
fi
work="${PIROZHOCHEK_EDITOR_SRC:-$here/.build}"
repo=https://github.com/MartinDelophy/ai-video-editor.git
commit="$(cat "$here/UPSTREAM_COMMIT")"

mkdir -p "$work"
cd "$work"
[ -d .git ] || git init -q
if ! git cat-file -e "$commit^{commit}" 2>/dev/null; then git fetch -q --depth 1 "$repo" "$commit"; fi
git checkout -q -f "$commit"
git clean -fdq -e node_modules
git apply "$here/upstream.patch"
cp -R "$here/overlay/." .
# В исходном lock-файле указано китайское зеркало npm. Контрольные суммы пакетов те же.
sed -i.bak 's#https://registry.npmmirror.com#https://registry.npmjs.org#g' package-lock.json && rm package-lock.json.bak
npm ci --no-audit --no-fund
PIROZHOCHEK_LITE="$lite" npx vite build --outDir "$out" --emptyOutDir

cd "$out"
# Рекламные страницы исходного проекта и его описания для поисковиков нам не нужны.
rm -rf .well-known about ai-video-editor ai-voiceover-generator articles automatic-caption-generator \
  browser-ai-music-generator faq features how-it-works local-ai-video-editor privacy talking-avatar-generator \
  agent-guide.md auth.md agent-protocol-not-found.txt geo.css llms.txt llms-full.txt robots.txt sitemap.xml \
  icons/timeline-studio-* assets/reference-timeline-studio.png
if [ "$lite" = 1 ]; then
  rm -rf vendor/migan-ort vendor/vocal-remover vendor/opencv.js assets/voice-samples assets/ort-*.wasm \
    vendor/mediapipe/vision/*_nosimd_* vendor/mediapipe/vision/*_module_*
fi
cp "$work/LICENSE" LICENSE-timeline-studio.txt
cp "$work/MODEL_LICENSES.md" .
cp "$here/../LICENSE" LICENSE.txt
# Лицензии библиотек, которые попали в сборку. Для libav (LGPL) там же описано, как её пересобрать.
mkdir -p licenses
cp "$work/src/vendor/libav-timeline-compat/BUILD.md" licenses/libav-build.md
node -e '
const fs = require("fs"), path = require("path"), root = process.argv[1];
for (const name of Object.keys(require(path.join(root, "package.json")).dependencies)) {
  const dir = path.join(root, "node_modules", name);
  if (name === "@ffmpeg/core" || !fs.existsSync(dir)) continue;
  const file = fs.readdirSync(dir).find((item) => /^(licen[cs]e|copying)/i.test(item));
  const meta = require(path.join(dir, "package.json"));
  const text = file && fs.statSync(path.join(dir, file)).isFile() ? fs.readFileSync(path.join(dir, file), "utf8") : `License: ${meta.license}`;
  fs.writeFileSync(path.join("licenses", name.replace(/[@/]/g, "_").replace(/^_/, "") + ".txt"), `${name} ${meta.version} · ${meta.homepage || ""}\n\n${text}`);
}' "$work"
printf '{"app": "pirozhochek-editor", "lite": %s, "upstream": "%s"}\n' "$([ "$lite" = 1 ] && echo true || echo false)" "$commit" > pirozhochek-editor.json
echo "Готово: $out"
