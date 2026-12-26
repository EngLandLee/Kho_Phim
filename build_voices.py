#!/usr/bin/env python3
"""Tải danh sách giọng đọc mới nhất của edge-tts → voices.json. Chạy: .venv/bin/python build_voices.py"""
import asyncio, json
from pathlib import Path
import edge_tts
V = [dict(id=v["ShortName"], locale=v["Locale"], g=v["Gender"][0], tags=v["VoiceTag"].get("VoicePersonalities", []), use=v["VoiceTag"].get("ContentCategories", []))
     for v in asyncio.run(edge_tts.list_voices())]
assert len(V) > 100
Path(__file__).with_name("voices.json").write_text(json.dumps(sorted(V, key=lambda v: v["id"]), ensure_ascii=False))
print(len(V), "giọng,", len({v["locale"].split("-")[0] for v in V}), "ngôn ngữ;", sorted({t for v in V for t in v["tags"]}))
