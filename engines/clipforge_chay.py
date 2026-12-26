"""Chạy ClipForge (engines/clipforge) cho kho phim, tắt hẳn các việc tự gửi ra ngoài: Drive, đăng bài, chạy tự động."""
import os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "clipforge"))
from clipforge import autopilot, worker

worker._drive_loop = worker._post_loop = lambda: None  # app.py khởi động các luồng này ngay khi được nạp
autopilot.start = lambda: None

import uvicorn
from clipforge.app import app

uvicorn.run(app, host="127.0.0.1", port=int(os.environ["CLIPFORGE_PORT"]), log_level="warning")
