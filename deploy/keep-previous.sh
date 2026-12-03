#!/bin/sh
# Before a deploy: keeps the images that are running now as :previous, so going back needs no build.   keep-previous.sh vibeloop-prod api worker
# It reads the running container, not :latest: after a deploy that failed, :latest is the version that never ran.
# Each deploy also leaves a kept-<date> tag: :previous can be a bad version after two deploys in a row. Remove old ones by hand.
set -eu
p="$1"; shift
for s in "$@"; do
  c=$(docker ps -q --filter "name=^$p-$s-1\$")
  if [ -n "$c" ]; then i=$(docker inspect -f '{{.Image}}' "$c"); docker tag "$i" "$p-$s:previous"; docker tag "$i" "$p-$s:kept-$(date -u +%Y%m%d-%H%M)"; echo "kept $p-$s:previous"; else echo "$p-$s isn't running: its last :previous stays"; fi
done
