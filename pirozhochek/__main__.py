# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Запуск: python3 -m pirozhochek … или python3 путь/к/pirozhochek/__main__.py …"""
import os
import sys

if sys.version_info < (3, 9):
    sys.exit("Нужен Python 3.9 или новее.")
if not __package__:  # запустили файлом, а не через -m: так нас вызывают Claude Code и Codex
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from pirozhochek.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
