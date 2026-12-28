#!/bin/zsh
# put_online.sh: the page, worker.js and the two films, on Cloudflare. The links stay the same every time.
#     FILM=<the film> SHORT=<the film in one minute> ./put_online.sh
set -e
cd "$(dirname "$0")"; export WRANGLER_SEND_METRICS=false WRANGLER_HIDE_BANNER=true
rm -rf public && mkdir public && cp -R ../page/. public/ && cp video.html public/
cp "${FILM:?must say where the film is}" public/debt-ring.mp4; cp "${SHORT:?must say where the short film is}" public/debt-ring-60s.mp4
[ -f poster.jpg ] && cp poster.jpg public/
(cd public && python3 -c 'import json, pathlib; print(json.dumps({f"/{film}": film.stat().st_size for film in pathlib.Path().glob("*.mp4")}))') > films.json
find public -name '.*' -type f -delete; find public -size +25M -print | grep . && { echo "too large for Cloudflare"; exit 1; }
if grep -rlE "sk-ant-|/Users/" public --include='*.js' --include='*.html' --include='*.css'; then echo "STOP: a key or a private path is inside"; exit 1; fi
npx -y wrangler@4.177.0 deploy "$@" 2>&1 | sed -E 's/[a-f0-9]{32}/(id)/g'
