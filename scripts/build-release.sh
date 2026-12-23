#!/usr/bin/env bash
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
# Собирает два архива релиза в dist/: плагин для Claude Code и скилл для claude.ai.
# В архивы попадают только файлы из git (последний коммит), без node_modules и роликов.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist && mkdir -p dist/tmp
git archive --format=zip -o dist/pirozhochek-plugin.zip HEAD .claude-plugin/plugin.json README.md LICENSE skills pirozhochek bin
git archive HEAD LICENSE skills/ai-film-production | tar -x -C dist/tmp
cp dist/tmp/LICENSE dist/tmp/skills/ai-film-production/LICENSE
(cd dist/tmp/skills && python3 -m zipfile -c ../../ai-film-production-skill.zip ai-film-production)
rm -rf dist/tmp
ls -l dist
