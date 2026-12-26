#!/usr/bin/env python3
"""Privacy-blur sensitive regions in the raw lab screenshots.

Reads screenshots/raw/*.png and writes screenshots/blurred/*.png (raw files untouched).
Blurred regions:
  * AWS Console top-right account menu (account name + 12-digit account ID) on 01-06
  * Unrelated personal S3 bucket names in the bucket list on 01 (lab bucket kept visible)
  * AWS Quick bottom-left sidebar email on 07-17b
  * Owner column email on 07
Each region is pixelated (downscale/upscale) and then Gaussian-blurred so the text
cannot be recovered or read by OCR.
"""
import glob, os
from PIL import Image, ImageFilter

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots")
RAW, OUT = os.path.join(BASE, "raw"), os.path.join(BASE, "blurred")
os.makedirs(OUT, exist_ok=True)

CONSOLE = ["01_s3_bucket_created.png", "02_s3_files_uploaded.png", "03_athena_settings.png",
           "04_athena_tables_created.png", "05_athena_q1_inference_audit.png",
           "06_athena_q3_combined_ground_truth.png"]

def obscure(im, box):
    x0, y0, x1, y1 = box
    region = im.crop(box)
    w, h = region.size
    small = region.resize((max(1, w // 14), max(1, h // 14)), Image.BILINEAR)
    region = small.resize((w, h), Image.NEAREST).filter(ImageFilter.GaussianBlur(radius=10))
    im.paste(region, box)

files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(RAW, "*.png")))
for fname in files:
    im = Image.open(os.path.join(RAW, fname)).convert("RGB")
    assert im.size == (1366, 641), (fname, im.size)
    if fname in CONSOLE:
        # account menu: "<account name> (<account id>)" + account name line underneath
        obscure(im, (1062, 0, 1360, 47))
    else:
        # AWS Quick bottom-left sidebar email under the user name
        obscure(im, (40, 604, 186, 630))
    if fname == "01_s3_bucket_created.png":
        # unrelated personal bucket names (the lab bucket row stays readable)
        for box in [(376, 350, 672, 377), (376, 377, 672, 403), (376, 403, 672, 429),
                    (376, 429, 672, 456), (376, 456, 672, 503), (376, 503, 672, 528),
                    (376, 528, 672, 554), (376, 580, 672, 608)]:
            obscure(im, box)
    if fname == "07_quick_space_created.png":
        # Owner column showing the email for each of the 4 uploaded files
        for y0, y1 in [(334, 364), (379, 409), (424, 454), (469, 499)]:
            obscure(im, (884, y0, 998, y1))
    im.save(os.path.join(OUT, fname), "PNG", optimize=True)
    print("blurred", fname)
print(len(files), "files written to", OUT)
