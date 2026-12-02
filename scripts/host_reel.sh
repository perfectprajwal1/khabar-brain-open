#!/usr/bin/env bash
# Publishes ONE finished reel (the joined draft_reel.mp4 only, never the face photo, voice or Kaggle clips)
# to the 'reels' branch of khabar-brain-open, served by GitHub Pages with a video content type.
# Usage: host_reel.sh <reel.mp4> <run id digits>. Prints url=... to GITHUB_OUTPUT. Needs OPEN_DEPLOY_KEY (deploy key on that repo only).
set -euo pipefail
REEL="$1"; RUN="$2"
[[ "$RUN" =~ ^[0-9]+$ ]] || { echo "run id must be digits"; exit 1; }
[[ "$(basename "$REEL")" == "draft_reel.mp4" ]] || { echo "only the finished reel draft_reel.mp4 may be hosted"; exit 1; }
KEYF="$(mktemp)"; printf '%s\n' "$OPEN_DEPLOY_KEY" > "$KEYF"; chmod 600 "$KEYF"
export GIT_SSH_COMMAND="ssh -i $KEYF -o StrictHostKeyChecking=accept-new -o IdentitiesOnly=yes"
WORK="$(mktemp -d)"
git clone -q --depth 1 --branch reels git@github.com:perfectprajwal1/khabar-brain-open.git "$WORK"
cp "$REEL" "$WORK/run-$RUN.mp4"
cd "$WORK"
git config user.name khabar-brain-bot; git config user.email noreply@example.com
git add -- "run-$RUN.mp4"
if git diff --cached --quiet; then
  echo "reel already on the reels branch (an earlier attempt committed it); checking it is live"
else
  git commit -q -m "Finished reel from run $RUN"
  git push -q origin reels
fi
rm -f "$KEYF"
URL="https://perfectprajwal1.github.io/khabar-brain-open/run-$RUN.mp4"
for i in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -I "$URL" || true)
  [ "$code" = "200" ] && break
  sleep 10
done
echo "pages status $code"
[ "$code" = "200" ] || { echo "hosted file not live after waiting"; exit 1; }
echo "url=$URL" >> "${GITHUB_OUTPUT:-/dev/null}"
