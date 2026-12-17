#!/usr/bin/env bash
# Puts the user app (https://<ADMIN_HOST>/app/) or the Ads Manager (…/ads/) on the web, and back. Shows what it would do; does it only with --yes.
#   API_URL=https://api.example.in publish-web.sh build app|ads OUT_FOLDER [--yes]     on a computer with Node: makes one .tgz and its .sha256
#   publish-web.sh install FILE.tgz FOLDER [--yes]      on the host: FOLDER is deploy/production/web-app or …/ads-portal
#   publish-web.sh back FOLDER [--yes]                  the version before; once more: forward again
# It copies no file to a server: production has no SSH port. The folder itself stays (Caddy has it mounted and wouldn't see a new one), and the last
# version's files stay beside the new ones, so a page that is open goes on working.
set -euo pipefail
YES=0; A=(); for x in "$@"; do if [ "$x" = --yes ]; then YES=1; else A+=("$x"); fi; done
die() { echo "$*" >&2; exit 1; }
usage() { sed -n 2,5p "$0" >&2; exit 2; }
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
go() { [ $YES = 1 ] || { echo "Nothing was changed. To do it, add --yes."; exit 0; }; }
list() { (cd "$1" && find . -type f | sort); }

put() {   # put SOURCE FOLDER
  local src="$1" d="$2" f
  [ -s "$src/index.html" ] || die "There is no index.html in the new version"
  mkdir -p "$d"; mkdir "$d.busy" 2>/dev/null || die "Another publish is running (or was cut off: then remove $d.busy)"
  trap 'rmdir "$d.busy"; rm -rf "$tmp"' EXIT
  [ -f "$d.files" ] || list "$d" > "$d.files"
  if [ -s "$d/index.html" ]; then
    rm -rf "$d.previous.new"; mkdir "$d.previous.new"
    tar -C "$d" -cf - -T "$d.files" | tar -C "$d.previous.new" -xf -
    rm -rf "$d.previous"; mv "$d.previous.new" "$d.previous"
  fi
  list "$src" > "$tmp/files"
  { grep -v '\.html$' "$tmp/files" || true; grep '\.html$' "$tmp/files"; } | while IFS= read -r f; do      # pages last: they name the other files
    mkdir -p "$d/$(dirname "$f")"; cp "$src/$f" "$d/$f.part"; chmod 644 "$d/$f.part"; mv -f "$d/$f.part" "$d/$f"
  done
  cp "$tmp/files" "$d.files"
  list "$d" | while IFS= read -r f; do [ -e "$src/$f" ] || [ -e "$d.previous/$f" ] || rm -f "$d/$f"; done
  find "$d" -type d -exec chmod 755 {} +
}

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
case "${A[0]:-}" in
build)
  [ ${#A[@]} = 3 ] || usage
  what="${A[1]}"; out="${A[2]}"; root="$(cd "$(dirname "$0")/../.." && pwd)"
  case "$what" in app) dir=mobile;; ads) dir=web;; *) usage;; esac
  [[ "${API_URL:-}" =~ ^https://[a-z0-9.-]+$ ]] || die "Set API_URL to the server's address, like https://api.example.in (no slash at the end)"
  [ -z "$(git -C "$root" status --porcelain)" ] || die "The checkout has uncommitted changes: a release is built from a commit"
  name="vibeloop-$what-$(git -C "$root" rev-parse --short=9 HEAD).tgz"
  echo "Build $root/$dir for $API_URL into $out/$name"; go
  [ -d "$root/$dir/node_modules" ] || die "Run npm ci in $root/$dir first"
  mkdir -p "$out"; out="$(cd "$out" && pwd)"; cd "$root/$dir"
  if [ "$what" = app ]; then EXPO_BASE_URL=/app EXPO_PUBLIC_API_URL="$API_URL" npx expo export --platform web --clear --output-dir "$tmp/new"; node scripts/web-squeeze.mjs "$tmp/new"
  else npx tsc -b; VITE_API_URL="$API_URL" npx vite build --outDir "$tmp/new" --emptyOutDir; node scripts/check-brand.mjs "$tmp/new"; fi      # web/package.json "build", into another folder
  grep -rqF "$API_URL" "$tmp/new" || die "The build doesn't name $API_URL: not kept"
  COPYFILE_DISABLE=1 tar -C "$tmp/new" -czf "$out/$name" .
  sha "$out/$name" > "$out/$name.sha256"; echo "Made $out/$name" ;;
install)
  [ ${#A[@]} = 3 ] || usage
  file="${A[1]}"; d="${A[2]%/}"
  [ -f "$file" ] && [ -f "$file.sha256" ] || die "Both $file and $file.sha256 are needed"
  [ "$(sha "$file")" = "$(cat "$file.sha256")" ] || die "The file isn't the one that was built (checksum)"
  case "$(basename "$file"):$(basename "$d")" in vibeloop-app-*:web-app|vibeloop-ads-*:ads-portal) ;; *) die "$(basename "$file") doesn't belong in $(basename "$d")";; esac
  mkdir "$tmp/new"; tar -C "$tmp/new" -xzf "$file"
  echo "Put $(list "$tmp/new" | wc -l | tr -d ' ') files of $(basename "$file") into $d; the version there now is kept in $d.previous"; go
  put "$tmp/new" "$d"; echo "Published" ;;
back)
  [ ${#A[@]} = 2 ] || usage
  d="${A[1]%/}"; [ -s "$d.previous/index.html" ] || die "No earlier version is kept for $d"
  echo "Put $d.previous back into $d; the version there now is kept in its place"; go
  cp -R "$d.previous" "$tmp/new"; put "$tmp/new" "$d"; echo "The earlier version is back" ;;
*) usage ;;
esac
