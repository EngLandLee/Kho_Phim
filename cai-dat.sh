#!/usr/bin/env bash
# Cài kho phim: ./cai-dat.sh            đủ mẫu phim (tải khoảng 2 GB)
#               ./cai-dat.sh --nhe      chỉ 2 bộ mẫu chính, nhanh và nhẹ
#               ./cai-dat.sh --cat-clip thêm phần cắt video dài thành clip (thêm khoảng 3 GB)
# Chạy lại bao nhiêu lần cũng được: phần đã có thì bỏ qua.
set -euo pipefail
cd "$(dirname "$0")"
NHE=; CLIP=
for a in "$@"; do case $a in --nhe) NHE=1 ;; --cat-clip) CLIP=1 ;; *) sed -n '2,5p' "$0"; exit 1 ;; esac; done
say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

say "1. Kiểm tra máy"
case "$(uname -s)" in Linux | Darwin) ;; *) echo "Kho chạy trên Linux và macOS. Trên Windows hãy dùng WSL2 (Ubuntu)."; exit 1 ;; esac
thieu=
can() { command -v "$1" >/dev/null || { echo "  ✗ thiếu $1: $2"; thieu=1; }; }
can git "https://git-scm.com"
can python3 "https://www.python.org (3.10 trở lên)"
can ffmpeg "Ubuntu: sudo apt install ffmpeg · macOS: brew install ffmpeg"
can npm "Node.js 22 trở lên, https://nodejs.org"
can uv "curl -LsSf https://astral.sh/uv/install.sh | sh"
can claude "Claude Code, https://claude.com/claude-code (cài xong chạy 'claude' một lần để đăng nhập)"
if command -v node >/dev/null && [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then echo "  ✗ Node.js cần 22 trở lên, máy đang có $(node -v)"; thieu=1; fi
if command -v python3 >/dev/null && ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then echo "  ✗ Python cần 3.10 trở lên"; thieu=1; fi
if ! command -v google-chrome >/dev/null && ! command -v google-chrome-stable >/dev/null && ! command -v chromium >/dev/null && [ ! -d "/Applications/Google Chrome.app" ]; then
  echo "  ✗ thiếu Google Chrome (dùng để dựng hình): https://www.google.com/chrome"; thieu=1; fi
[ -z "$thieu" ] || { echo; echo "Cài các phần còn thiếu ở trên rồi chạy lại ./cai-dat.sh"; exit 1; }
echo "  đủ"

say "2. Tải các bộ mẫu từ nguồn gốc"
tai() { # thư mục, repo, commit
  if [ -d "$1/.git" ] && [ "$(git -C "$1" rev-parse HEAD 2>/dev/null)" = "$3" ] && [ -n "$(ls "$1")" ]; then return; fi
  echo "  ↓ $1"
  mkdir -p "$1"; git -C "$1" init -q
  git -C "$1" remote get-url origin >/dev/null 2>&1 || git -C "$1" remote add origin "$2"
  local n; for n in 1 2 3; do git -C "$1" fetch -q --depth 1 origin "$3" && break; [ $n = 3 ] && { echo "Không tải được $2. Kiểm tra mạng rồi chạy lại."; exit 1; }; sleep 3; done
  git -C "$1" -c advice.detachedHead=false checkout -q -f FETCH_HEAD
}
while read -r d repo sha; do
  case $d in '' | '#'*) continue ;; engines/clipforge) [ -n "$CLIP" ] || continue ;; engines/explainer-video | templates/lemo-opuscar) ;; *) [ -z "$NHE" ] || continue ;; esac
  tai "$d" "$repo" "$sha"
done < nguon.txt

say "3. Cài máy dựng"
E=engines/explainer-video
if git -C $E apply --check ../../va/explainer-video.patch 2>/dev/null; then git -C $E apply ../../va/explainer-video.patch
elif ! git -C $E apply -R --check ../../va/explainer-video.patch 2>/dev/null; then echo "Không vá được $E (phần chọn giọng đọc). Xoá thư mục đó rồi chạy lại."; exit 1; fi
[ -d $E/node_modules/playwright-core ] || (cd $E && npm install --no-audit --no-fund --loglevel=error)
[ -x .venv/bin/python ] || uv venv -q --python 3.13 .venv
uv pip install -q --python .venv/bin/python -r requirements.txt
LEMO_OPUSCAR_HOME="$PWD/templates/lemo-opuscar" sh templates/lemo-opuscar/plugin/skills/lemo-opuscar/scripts/setup.sh deps
[ -n "$NHE" ] || .venv/bin/python build_kho.py | head -1

if [ -n "$CLIP" ]; then
  say "4. Cài máy cắt clip"
  C=engines/clipforge
  [ -x $C/.venv/bin/python ] || uv venv -q --python 3.12 $C/.venv
  uv pip install -q --python $C/.venv/bin/python -r va/clipforge-requirements.txt
  if command -v nvidia-smi >/dev/null; then uv pip install -q --python $C/.venv/bin/python nvidia-cublas-cu12 'nvidia-cudnn-cu12==9.*'; fi # nghe tiếng nói bằng card đồ hoạ
fi

say "Xong. Mở kho bằng lệnh: python3 kho.py"
echo "Trang sẽ mở ở http://127.0.0.1:8765"
