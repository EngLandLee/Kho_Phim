# Kho Phim

Gõ một ý tưởng, Claude viết kịch bản, bạn duyệt, rồi nhận về phim hoàn chỉnh có hình động, giọng đọc, nhạc và phụ đề. Mọi thứ chạy trên máy của bạn, trong một trang web riêng.

![Kho mẫu](docs/mau.jpg)

## Có gì

- **Tạo phim** từ một ý tưởng: 10 giây đến 3 phút, khổ ngang, dọc hoặc cả hai, 309 giọng đọc của 75 ngôn ngữ.
- **Duyệt kịch bản trước khi dựng:** xem lời từng cảnh và ảnh phác, sửa thẳng hoặc bảo Claude viết lại.
- **Kho gần 1.500 mẫu phim và hiệu ứng** có ảnh xem trước, tìm và lọc được.
- **Thêm ngôn ngữ** cho phim đã xong: giữ hình, thay giọng, phụ đề và chữ trên hình.
- **Cắt clip:** đưa một video dài, nhận về các clip dọc có phụ đề cho TikTok, Reels, Shorts.
- Sửa phim bằng lời, đổi về bản trước, hàng đợi, thùng rác.

![Tạo phim](docs/tao.jpg)

## Cài đặt

Cần Linux hoặc macOS (Windows thì dùng WSL2), khoảng 6 GB ổ đĩa trống, và:

| Phần mềm | Ghi chú |
|---|---|
| [Claude Code](https://claude.com/claude-code) | đã đăng nhập. Mỗi phim dùng hạn mức Claude của bạn |
| [Google Chrome](https://www.google.com/chrome) | để dựng hình |
| [Node.js](https://nodejs.org) 22+, Python 3.10+, git, [ffmpeg](https://ffmpeg.org), [uv](https://docs.astral.sh/uv/) | thiếu gì script cài đặt sẽ báo |

```bash
git clone https://github.com/EngLandLee/Kho_Phim.git
cd Kho_Phim
./cai-dat.sh
python3 kho.py
```

Trang tự mở ở http://127.0.0.1:8765. Lần sau chỉ cần chạy `python3 kho.py`.

Tuỳ chọn:

- `./cai-dat.sh --nhe`: chỉ tải 2 bộ mẫu chính, nhanh và nhẹ hơn. Chạy lại không có `--nhe` để tải đủ.
- `./cai-dat.sh --cat-clip`: cài thêm phần cắt clip (khoảng 3 GB, có card NVIDIA thì nhanh hơn nhiều).

## Nên biết trước khi dùng

- **Quyền của Claude:** khi bạn bấm "Tạo phim", kho chạy Claude Code với `--permission-mode bypassPermissions`, tức là Claude tự ghi file và chạy lệnh trên máy bạn mà không hỏi lại. Chỉ dùng trên máy của bạn, với ý tưởng do bạn viết.
- **Chỉ mở trên máy mình:** trang chỉ nghe ở 127.0.0.1. Đừng mở cổng ra mạng ngoài.
- **Mức tốn:** đo thử một phim 30 giây có cả bản ngang và dọc tốn tương đương 7 đến 8 USD theo giá API, dựng khoảng 20 phút. Dùng gói thuê bao thì trừ vào hạn mức.
- **Dữ liệu gửi ra ngoài:** ý tưởng và kịch bản gửi cho Claude; lời đọc gửi cho dịch vụ giọng đọc của Microsoft (edge-tts).
- **Cắt clip:** chỉ dùng video của bạn hoặc video bạn được phép dùng.

## Giấy phép của các bộ mẫu

Repo này không chứa mã của các bộ mẫu. `cai-dat.sh` tải chúng từ repo gốc của từng tác giả (danh sách trong [nguon.txt](nguon.txt)), và mỗi bộ có giấy phép riêng. Trước khi kiếm tiền từ video, hãy chú ý:

- `video-talkcraft`, `onetake`: chỉ phi thương mại.
- `remotion-templates`: tác giả không ghi giấy phép. Remotion yêu cầu công ty lớn mua giấy phép, xem remotion.dev/license.
- `lemo-opuscar`: phim làm ra là của bạn, kể cả thương mại; tài liệu hướng dẫn của họ thì không được bán hay chia sẻ lại.
- Mẫu mô phỏng kênh nổi tiếng: đừng dùng tên, logo hay nhân vật của họ.

Ảnh xem trước trong `previews/hf` lấy từ [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0), `previews/nut` từ [hyperframes-motion-library](https://github.com/nutllwhy/hyperframes-motion-library) (MIT). Phông Be Vietnam Pro theo SIL Open Font License (`fonts/OFL.txt`). Phần cắt clip dùng [ClipForge](https://github.com/chinhanxt/clipforge) (MIT), chạy với các chức năng tự đăng bài và gửi Google Drive đã tắt.

## Kiểm thử

```bash
python3 tests/test.py   # dùng Claude giả, không tốn hạn mức (cần Linux)
```
