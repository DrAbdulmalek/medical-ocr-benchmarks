#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مولّد مجموعة اختبار عربية اصطناعية — أرضيات معلومة (ground truth) مضمونة.

أربع طبقات (strata) تحاكي أنماط المستندات في منظومة المستخدم:
  printed_clean  جُمل عربية مطبوعة نظيفة
  printed_noisy  نفس المولد مع ضجيج وحبيبات وميلان خفيف وتشويش بصري
  mixed_ar_en    أسطر مختلطة عربي/لاتيني مع أسماء أدوية وجرعات رقمية
  med_names      أسماء أدوية عربية بتركيزاتها

النص الحقيقي يُخزن بحاله المنطقي (كما يُقرأ)، والصورة تُرسم بالتشكيل البصري
الصحيح عبر arabic_reshaper + python-bidi (أي ما سيراه أي محرك OCR فعليًا).
"""
import argparse
import csv
import json
import random
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from PIL import features

# مع libraqm يطبّق Pillow التشكيل وbidi بنفسه على النص المنطقي؛
# بدونه نستخدم reshaper+bidi ونمرر النص البصري كما هو (بلا direction).
HAS_RAQM = features.check("raqm")

FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SENTENCES = [
    "المريض يشكو من ألم في الصدر منذ ثلاثة أيام",
    "يلزم فحص الدم الكامل قبل بدء العلاج",
    "النتيجة المحتملة للعملية الجراحية مشجعة",
    "يستمر العلاج أسبوعين ثم نعيد التقييم",
    "الحرارة ثمانية وثلاثون درجة والنبض منتظم",
    "أظهرت الأشعة التهابًا خفيفًا في الرئة اليمنى",
    "يجب شرب كميات كافية من الماء يوميًا",
    "الحساسية تجاه البنسلين مسجلة في الملف",
    "نسبة السكر في الدم أعلى من المعدل الطبيعي",
    "يُنصح بالراحة التامة لمدة ثلاثة أيام",
    "التقرير المختبري يبين فقر دم خفيف",
    "ارتفاع ضغط الدم يتطلب متابعة شهرية",
]
MIXED_LINES = [
    "Amoxicillin 500 mg مرتين يوميًا بعد الأكل",
    "Paracetamol 650 mg عند اللزوم للحرارة",
    "Metformin 850 mg قرص صباحًا ومساءً",
    "Omeprazole 20 mg قبل الفطور بنصف ساعة",
    "Amlodipine 5 mg قرص واحد يوميًا",
    "Azithromycin 250 mg ثلاثة أيام متتالية",
    "Ventolin inhaler رشة كل ست ساعات",
    "Insulin Lantus 10 units قبل النوم",
]
MED_NAMES = [
    "أموكسيسيلين 500 ملغ كبسولات",
    "باراسيتامول 650 ملغ أقراص",
    "ميتفورمين 850 ملغ أقراص مغلفة",
    "أوميبرازول 20 ملغ كبسولات",
    "أملوديبين 5 ملغ أقراص",
    "أزيثروميسين 250 ملغ أقراص",
    "سالبوتامول بخاخ تنفسي",
    "إنسولين لانتوس وحدات دولية",
]


def render_line(text: str, font, draw, x: int, y: int) -> None:
    if HAS_RAQM:
        draw.text((x, y), text, font=font, fill=(15, 15, 20),
                  direction="rtl")
    else:
        draw.text((x, y), get_display(arabic_reshaper.reshape(text)),
                  font=font, fill=(15, 15, 20))


def make_image(text_lines, out_path: Path, font_size: int, bold: bool,
               noise: bool, seed: int) -> None:
    rng = random.Random(seed)
    font = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, font_size)
    # قياس عرض كل سطر فعليًا (بالتشكيل الصحيح) بدل عرض ثابت يقص بداية RTL
    scratch = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    dir_kw = {"direction": "rtl"} if HAS_RAQM else {}
    widest = 0
    for line in text_lines:
        probe = line if HAS_RAQM else get_display(arabic_reshaper.reshape(line))
        b = scratch.textbbox((0, 0), probe, font=font, **dir_kw)
        widest = max(widest, b[2] - b[0])
    width = int(widest) + 140
    height = 90 + 64 * len(text_lines)
    img = Image.new("RGB", (width, height), (250, 248, 244))
    draw = ImageDraw.Draw(img)
    y = 44
    for line in text_lines:
        render_line(line, font, draw, 70, y)
        y += 64
    if noise:
        px = img.load()
        for _ in range(img.width * img.height // 55):
            px[rng.randrange(img.width), rng.randrange(img.height)] = (
                rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
        img = img.filter(ImageFilter.GaussianBlur(0.6))
        img = img.rotate(rng.uniform(-1.8, 1.8), expand=False,
                         fillcolor=(250, 248, 244))
    img.save(out_path, "PNG")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="corpus", help="مجلد المخرجات")
    ap.add_argument("--per-stratum", type=int, default=10)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    strata = {
        "printed_clean": [(s,) for s in SENTENCES],
        "printed_noisy": [(s,) for s in SENTENCES],
        "mixed_ar_en": [(l,) for l in MIXED_LINES],
        "med_names": [(n,) for n in MED_NAMES],
    }
    rows = []
    idx = 0
    for stratum, pools in strata.items():
        pool = list(pools)
        random.Random(42).shuffle(pool)
        for i in range(args.per_stratum):
            lines = pool[i % len(pool)]
            if stratum == "mixed_ar_en" and i % 3 == 0 and i + 1 < len(pool):
                lines = lines + pool[(i + 1) % len(pool)]
            idx += 1
            noisy = stratum == "printed_noisy"
            fname = f"{stratum}_{i:02d}.png"
            make_image(lines, out / fname,
                       font_size=34 if not noisy else 32,
                       bold=(i % 2 == 0), noise=noisy, seed=1000 + idx)
            rows.append({"image": fname, "stratum": stratum,
                         "text": " ".join(lines)})
    with open(out / "ground_truth.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["image", "stratum", "text"])
        w.writeheader()
        w.writerows(rows)
    meta = {"count": len(rows),
            "strata": {s: sum(1 for r in rows if r["stratum"] == s)
                       for s in strata},
            "fonts": [FONT_REG, FONT_BOLD], "seed": 42}
    (out / "manifest.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ {len(rows)} صورة في {out} — {meta['strata']}")


if __name__ == "__main__":
    main()
