#!/usr/bin/env bash
# Dựng tinyasr (máy nghe lại giọng) và lấy mô hình tiếng Việt vào ~/.cache/tinyasr. Hỏng thì thôi: phần dựng phim tự quay về Whisper.
# Ghim đúng bản đã thử. Đổi bản thì đổi cả "key: tinyasr-..." trong các tệp workflows.
set -e
BAN=c2e03f26442ab2e4b9e14c3919a85eede2f86d84
RA="${TINYASR_DIR:-$HOME/.cache/tinyasr}"
if [ -f "$RA/xong" ] && [ "$(cat "$RA/xong")" = "$BAN" ]; then echo "tinyasr đã có sẵn"; exit 0; fi
TAM=$(mktemp -d); trap 'rm -rf "$TAM"' EXIT; T0=$SECONDS
git init -q "$TAM/ma"; cd "$TAM/ma"
git remote add origin https://github.com/dkaraush/tinyasr.git
git sparse-checkout set --no-cone /Cargo.toml /src/ /models/vi.tzf.gz /models/silero_vad.onnx.gz
git fetch -q --depth 1 --filter=blob:none origin "$BAN"; git checkout -q FETCH_HEAD
cargo rustc --release --features c-api --lib --crate-type cdylib --target-dir "$TAM/dung"
rm -rf "$RA"; mkdir -p "$RA"
cp "$TAM"/dung/release/libtinyasr.so "$RA/"
gzip -dc models/vi.tzf.gz > "$RA/vi.tzf"; gzip -dc models/silero_vad.onnx.gz > "$RA/silero_vad.onnx"
echo "$BAN" > "$RA/xong"; echo "Cài tinyasr: $((SECONDS - T0)) giây"
