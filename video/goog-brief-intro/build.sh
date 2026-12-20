#!/usr/bin/env bash
# Goog Brief intro — build + render with Baku (headless Blender), no Blender GUI,
# no Python bpy, no external ffmpeg: Baku renders the PNG sequence and encodes
# the H.264 MP4 itself (render.sequence --encode_mp4).
#
# Usage:
#   ./build.sh            # full pipeline: build scene -> QA stills -> MP4
#   ./build.sh build      # only (re)build the scene + save the .blend
#   ./build.sh qa         # only render QA stills + contact sheet
#   ./build.sh render     # only render frames 1-120 and encode the MP4
#
# Prereq: Baku's `ba` on PATH (https://github.com/anomalyco/baku):
#   curl -fsSL https://anoma.ly/release/baku/cli/stable/install | sh
# Env overrides: SAMPLES (default 32), FRAMES (default 120), SESSION,
# WIDTH/HEIGHT (render only, default 1920x1080). Low-spec delivery example
# (CPU-only, measured ~30 s/frame on 2 shared vCPUs):
#   WIDTH=960 HEIGHT=540 SAMPLES=6 FRAMES=96 ./build.sh render
set -eo pipefail

cd "$(dirname "$0")"
DIR="$PWD"
SESSION="${SESSION:-googbrief-intro}"
SAMPLES="${SAMPLES:-32}"
FRAMES="${FRAMES:-120}"
command -v ba >/dev/null || { echo "ba (Baku) not on PATH — install: curl -fsSL https://anoma.ly/release/baku/cli/stable/install | sh" >&2; exit 1; }

phase="${1:-all}"

if [ "$phase" = all ] || [ "$phase" = build ]; then
  echo "== build scene =="
  ba --session "$SESSION" script scene.js --root "$DIR" --timeout_ms 600000 \
    --params "{\"blend\":\"$DIR/goog-brief-intro.blend\",\"samples\":$SAMPLES,\"frames\":$FRAMES}"
fi

if [ "$phase" = all ] || [ "$phase" = qa ]; then
  echo "== QA stills =="
  mkdir -p "$DIR/qa"
  ba --session "$SESSION" script --root "$DIR" --timeout_ms 900000 \
    --params "{\"qa_dir\":\"$DIR/qa\"}" - <<'EOF'
const frames = [1, 30, 60, 95, 120];
const paths = [];
const prevSamples = C.scene.cycles.samples;
C.scene.cycles.samples = 16;
for (const f of frames) {
  C.scene.frame_set(f);
  const p = await ba.render.frame({ path: `${params.qa_dir}/qa_${f}.png`, engine: 'CYCLES', device: 'CPU', percentage: 50, attach: 'none' });
  paths.push(p.path);
}
C.scene.cycles.samples = prevSamples;
return { paths };
EOF
fi

if [ "$phase" = all ] || [ "$phase" = render ]; then
  echo "== render sequence + encode MP4 =="
  mkdir -p "$DIR/frames"
  rm -f "$DIR/goog-brief-intro.mp4"
  ba --session "$SESSION" render.sequence \
    --out_dir "$DIR/frames" \
    --frame_start 1 --frame_end "$FRAMES" \
    --width "${WIDTH:-1920}" --height "${HEIGHT:-1080}" \
    --samples "$SAMPLES" --encode_mp4 "$DIR/goog-brief-intro.mp4"
  ba --session "$SESSION" session.shutdown || true
fi

echo "== done =="
ls -lh "$DIR/goog-brief-intro.mp4" "$DIR/goog-brief-intro.blend" 2>/dev/null || true
