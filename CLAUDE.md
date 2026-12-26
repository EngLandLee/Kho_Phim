# Kho làm phim

- Giao diện: `python3 kho.py` mở http://127.0.0.1:8765 (trang chủ, kho mẫu, tạo phim, phim của tôi). Mã giao diện: `ui.html`; máy chủ: `kho.py`. "Tạo phim" và "Sửa phim" chạy `claude -p` ngầm với bypassPermissions, mỗi lúc một phim, còn lại xếp hàng. Phim ra ở `films/<tên>/phim.mp4` (bản dọc `phim-doc.mp4`), nhật ký `job.jsonl`; phim xoá nằm ở `films/_thung-rac`. Kiểm thử: `python3 tests/test.py`.
- Các lượt chạy của một phim (`act` trong `job.json`): `script` (viết `kich-ban.json` + `phac-*.jpg`, rồi chờ người dùng duyệt) → `build` → tuỳ chọn `edit`, `lang` (thêm `phim-<mã>.mp4`, `phim-<mã>-doc.mp4`, `phim-<mã>.srt`, không đụng phim gốc). Dựng hỏng mà chưa có mp4 thì phim quay về bước duyệt.
- Kho mẫu: `.venv/bin/python build_kho.py` quét `templates/`, `engines/` → `templates.json` (kind=style là mẫu phim, kind=block là hiệu ứng; `note` là lưu ý giấy phép). Ảnh và clip xem thử nằm ở `previews/`. Thêm repo mới thì thêm vòng lặp trong file này rồi chạy lại và khởi động lại kho.py.
- Cắt clip (`#/cat`): video dài → clip dọc, dùng ClipForge ở `engines/clipforge` (MIT, commit 0e29430, môi trường riêng `.venv` Python 3.12). kho.py tự bật nó ở cổng 7860 qua `engines/clipforge_chay.py` khi mở trang; dữ liệu và nhật ký ở `clips/` (`clips/may.log`). File khởi động đó tắt hẳn gửi Google Drive, đăng bài và chế độ tự động của ClipForge: đừng chạy bằng `run.sh` của nó, vì mặc định nó gửi clip lên Drive. Không cài torch/onnx2torch (nặng khoảng 5 GB): tách người khỏi nền chạy bằng CPU. Tắt máy cắt: `pkill -f clipforge_chay.py`.
- `engines/explainer-video`: máy dựng chính (132 style). `templates/`: các bộ style khác. `skills/`: skill đạo diễn, dựng phim.
- `catalogs/` chỉ có trên máy gốc, không nằm trong repo GitHub. `catalogs/opus56-prompts`: hơn 2.300 prompt của video Opus 5.6 (tìm bằng `grep -ril "từ khoá" catalogs/opus56-prompts/prompts`). `catalogs/awesome-claude-video-skills.md`: danh mục 750 repo.
- Mỗi phim nằm trong `films/<tên-phim>/`.
- Cài trên máy mới: `./cai-dat.sh`. Nguồn và phiên bản các bộ tải về: `nguon.txt`; sửa cục bộ của explainer-video: `va/explainer-video.patch`. Thêm repo mẫu thì ghi thêm vào `nguon.txt`.

## Khi dựng phim

- Khán giả là quốc tế: mặc định tiếng Anh, trừ khi người dùng nói khác.
- Chọn giọng cụ thể: `voices.json` (cập nhật: `.venv/bin/python build_voices.py`). explainer-video nhận `voice: "en-GB-OliverNeural"`, `rate: "-6%"` trong meta (sửa cục bộ ở `core/build-film.mjs`).
- Trước khi chạy lệnh Python/explainer-video: `export PATH="$PWD/.venv/bin:$PATH"` ở thư mục gốc của kho (Python hệ thống thiếu numpy, Pillow, edge-tts).
- Phim tiếng Việt: đặt `lang: "vi"` (nam) hoặc `"vi-female"` (nữ) trong `EXPLAINER_META`. Hai giọng này là sửa cục bộ trong `core/audio/tts_align.py`, `git pull` có thể xung đột. edge-tts gửi lời thoại lên dịch vụ của Microsoft.
- Xem khung hình thật trước khi giao phim, nhất là dấu tiếng Việt.
- `lumreels` là app riêng, chưa cài (`npm install` có chạy postinstall chép font).

## Giấy phép (trước khi dùng kiếm tiền)

- `onetake`, `video-talkcraft`: chỉ phi thương mại. `lemo-opuscar`: phim làm ra là của mình, kể cả thương mại (LICENSE, mục "Films you make"); chỉ cấm bán/chia sẻ lại tài liệu hướng dẫn (CC BY-NC).
- `remotion-templates`: không ghi giấy phép. Remotion: công ty lớn cần mua license, xem remotion.dev/license.
- Style mô phỏng kênh nổi tiếng: không dùng tên, logo, nhân vật của họ.
