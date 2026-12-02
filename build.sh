#!/bin/bash
# Сборка NovaOS Track R (запускать на Debian/Ubuntu от root, нужен интернет).
set -e
cd "$(dirname "$0")"
chmod +x auto/* config/hooks/live/* config/includes.chroot/usr/local/bin/* 2>/dev/null || true
lb clean --purge || true
lb config
lb build
mv -f live-image-amd64.hybrid.iso NovaOS.iso
ls -lh NovaOS.iso
