#!/usr/bin/env python3
"""
prepare_for_edgeimpulse.py
--------------------------
Chuẩn bị dataset cho Edge Impulse upload thủ công qua web UI hoặc CLI.

Output structure:
  ei_upload/
    train/
      vung_oi_mo_ra_vn/
      open_sesame_en/
      noise/
      unknown/
    test/
      vung_oi_mo_ra_vn/
      open_sesame_en/
      noise/
      unknown/

Edge Impulse nhận folder name là label, nên chỉ cần drag-drop từng folder.
"""

import os
import shutil
import random
from pathlib import Path

# ── Config ──────────────────────────────────────────────────────────────────
DATASET_DIR = Path("dataset")
OUTPUT_DIR  = Path("ei_upload")
TRAIN_RATIO = 0.80
SEED        = 42

LABEL_MAP = {
    "vung_oi_mo_ra_vn":     "vung_oi_mo_ra_vn",
    "open_sesame_en":       "open_sesame_en",
    "sesam_oeffne_dich_de": "sesam_oeffne_dich_de",
    "noise":                "noise",
    "unknown":              "unknown",
}
# ────────────────────────────────────────────────────────────────────────────

random.seed(SEED)

def split_and_copy(src_folder: Path, label: str, train_dir: Path, test_dir: Path):
    files = sorted([f for f in src_folder.iterdir() if f.suffix == ".wav"])
    if not files:
        print(f"  ⚠️  {src_folder.name}: no .wav files found, skipping")
        return 0, 0

    random.shuffle(files)
    n_train = int(len(files) * TRAIN_RATIO)
    train_files = files[:n_train]
    test_files  = files[n_train:]

    # Create output dirs
    (train_dir / label).mkdir(parents=True, exist_ok=True)
    (test_dir  / label).mkdir(parents=True, exist_ok=True)

    for f in train_files:
        shutil.copy2(f, train_dir / label / f"{label}.{f.name}")
    for f in test_files:
        shutil.copy2(f, test_dir  / label / f"{label}.{f.name}")

    return len(train_files), len(test_files)


def main():
    if OUTPUT_DIR.exists():
        print(f"⚠️  Output dir '{OUTPUT_DIR}' already exists. Removing and recreating...")
        shutil.rmtree(OUTPUT_DIR)

    train_dir = OUTPUT_DIR / "train"
    test_dir  = OUTPUT_DIR / "test"

    print(f"\n📂 Source: {DATASET_DIR.resolve()}")
    print(f"📦 Output: {OUTPUT_DIR.resolve()}")
    print(f"📊 Split:  {int(TRAIN_RATIO*100)}% train / {int((1-TRAIN_RATIO)*100)}% test\n")

    total_train, total_test = 0, 0
    summary = []

    for folder_name, label in LABEL_MAP.items():
        src = DATASET_DIR / folder_name
        if not src.exists():
            print(f"  ⚠️  {folder_name}: folder not found, skipping")
            continue

        n_tr, n_te = split_and_copy(src, label, train_dir, test_dir)
        total_train += n_tr
        total_test  += n_te
        summary.append((folder_name, label, n_tr, n_te))
        print(f"  ✅  {folder_name:20s} → '{label}' : {n_tr} train + {n_te} test = {n_tr+n_te} total")

    print(f"\n{'─'*55}")
    print(f"  TOTAL: {total_train} train + {total_test} test = {total_train+total_test} files")
    print(f"{'─'*55}\n")

    print("📋 Edge Impulse upload steps:")
    print("  1. Mở https://studio.edgeimpulse.com → project của bạn")
    print("  2. Vào tab 'Data acquisition' → 'Upload data'")
    print(f"  3. Upload train/: chọn tất cả files trong từng subfolder")
    print(f"     - Split: 'Training'")
    print(f"     - Label: để Edge Impulse tự detect từ folder name")
    print(f"  4. Upload test/: tương tự, chọn 'Testing'")
    print()
    print("  Hoặc dùng Edge Impulse CLI:")
    print("  $ npm install -g edge-impulse-cli")
    print(f"  $ edge-impulse-uploader --label vung_oi_mo_ra_vn     --category training ei_upload/train/vung_oi_mo_ra_vn/*.wav")
    print(f"  $ edge-impulse-uploader --label open_sesame_en       --category training ei_upload/train/open_sesame_en/*.wav")
    print(f"  $ edge-impulse-uploader --label sesam_oeffne_dich_de --category training ei_upload/train/sesam_oeffne_dich_de/*.wav")
    print(f"  $ edge-impulse-uploader --label noise                --category training ei_upload/train/noise/*.wav")
    print(f"  $ edge-impulse-uploader --label unknown              --category training ei_upload/train/unknown/*.wav")


if __name__ == "__main__":
    main()
