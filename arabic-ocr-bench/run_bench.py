#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عدّاء المقارنة الموحد لمحركات OCR على المجموعة العربية الاصطناعية.

المحركات:
  stub-oracle   يعيد النص الحقيقي كما هو — يثبت سلامة عدّادات CER/WER (يجب أن يساوي 0)
  tesseract     tesseract ثنائي العملية (افتراضي ara+eng، يتطلب --tessdata بحزمة ara)
  hunyuan-vlm   خادم HunyuanOCR المحلي عبر llama-server (نفس عقد محول ocr-core:
                /v1/chat/completions + data URL + alias HYVL + ثقة 0.0 مجهولة)

المقاييس: CER (ليفنشتاين على المحارف) وWER على الكلمات — بالنسبة لطول النص الحقيقي.
المخرجات: results.csv لكل صورة × محرك + summary.md بأوسط القيم لكل طبقة.
"""
import argparse
import base64
import csv
import json
import mimetypes
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_PROMPT = (
    "Extract all readable content from this document image in Markdown. "
    "Preserve reading order, tables, and mathematical expressions. "
    "Do not guess illegible text; mark uncertain spans as [unclear]."
)


def levenshtein(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    ref, hyp = ref.strip(), hyp.strip()
    if not ref:
        return 0.0 if not hyp else 1.0
    return levenshtein(ref, hyp) / len(ref)


def wer(ref: str, hyp: str) -> float:
    rw, hw = ref.split(), hyp.split()
    if not rw:
        return 0.0 if not hw else 1.0
    return levenshtein(rw, hw) / len(rw)


class OracleEngine:
    name = "stub-oracle"

    def run(self, image: Path, ref: str) -> tuple[str, str]:
        return ref, "ok"


class TesseractEngine:
    def __init__(self, tessdata: str, langs: str = "ara+eng"):
        self.name = f"tesseract({langs})"
        self.tessdata = tessdata
        self.langs = langs

    def run(self, image: Path, ref: str) -> tuple[str, str]:
        import os
        env = dict(os.environ)
        if self.tessdata:
            env["TESSDATA_PREFIX"] = self.tessdata
        proc = subprocess.run(
            ["tesseract", str(image), "stdout", "-l", self.langs, "--psm", "6"],
            capture_output=True, text=True, env=env, timeout=60)
        text = proc.stdout.strip()
        if proc.returncode != 0:
            return text, f"tesseract exit {proc.returncode}: {proc.stderr.strip()[:80]}"
        return text, "ok"


class HunyuanVLMEngine:
    """نفس عقد المحول في ocr-core: loopback افتراضيًا، ثقة 0.0، بلا تنزيل أوزان."""

    def __init__(self, base_url="http://127.0.0.1:8080/v1", model="HYVL",
                 timeout=180.0, probe_timeout=5.0, allow_remote=False):
        self.name = "hunyuan-vlm"
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.probe_timeout = probe_timeout
        parsed = urllib.parse.urlparse(self.base_url)
        host = (parsed.hostname or "").lower()
        loopback = host in {"localhost", "::1"} or host.startswith("127.")
        if not loopback and not allow_remote:
            raise ValueError("Non-loopback endpoint blocked; "
                             "pass --allow-remote explicitly")

    def _post(self, url, payload, timeout):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json",
                                     "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def available(self) -> bool:
        try:
            r = self._post(self.base_url + "/models", None, self.probe_timeout)
            return isinstance(r.get("data"), list)
        except Exception:
            return False

    def run(self, image: Path, ref: str) -> tuple[str, str]:
        mime = mimetypes.guess_type(image.name)[0] or ""
        b64 = base64.b64encode(image.read_bytes()).decode("ascii")
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": DEFAULT_PROMPT},
                {"type": "image_url",
                 "image_url": {"url": f"data:{mime};base64,{b64}"}}]}],
            "temperature": 0, "max_tokens": 8192,
        }
        resp = self._post(self.base_url + "/chat/completions", payload,
                          self.timeout)
        return resp["choices"][0]["message"]["content"].strip(), "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--tessdata", default="", help="مجلد TESSDATA (به ara)")
    ap.add_argument("--langs", default="ara+eng")
    ap.add_argument("--hunyuan-url", default="",
                    help="مثال: http://127.0.0.1:8080/v1 — فارغ = تخطَّ المحرك")
    ap.add_argument("--allow-remote", action="store_true")
    args = ap.parse_args()

    corpus = Path(args.corpus)
    gt = list(csv.DictReader(open(corpus / "ground_truth.csv",
                                  encoding="utf-8-sig")))
    engines = [OracleEngine(),
               TesseractEngine(args.tessdata, args.langs)]
    if args.hunyuan_url:
        hy = HunyuanVLMEngine(args.hunyuan_url,
                              allow_remote=args.allow_remote)
        if hy.available():
            engines.append(hy)
        else:
            print("⚠ خادم Hunyuan لا يستجيب على", args.hunyuan_url,
                  "— يُتخطى (شغّل llama-server أولًا)")

    out_rows, agg = [], {}
    for eng in engines:
        for r in gt:
            t0 = time.perf_counter()
            status = "ok"
            try:
                hyp, status = eng.run(corpus / r["image"], r["text"])
            except Exception as exc:
                hyp, status = "", f"{type(exc).__name__}: {exc}"
            dt = (time.perf_counter() - t0) * 1000
            out_rows.append({"engine": eng.name, "stratum": r["stratum"],
                             "image": r["image"], "ref": r["text"], "hyp": hyp,
                             "cer": round(cer(r["text"], hyp), 4),
                             "wer": round(wer(r["text"], hyp), 4),
                             "ms": round(dt), "status": status})
            agg.setdefault((eng.name, r["stratum"]), []).append(
                (cer(r["text"], hyp), wer(r["text"], hyp)))

    with open("results.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["engine", "stratum", "image",
                                           "ref", "hyp", "cer", "wer",
                                           "ms", "status"])
        w.writeheader()
        w.writerows(out_rows)

    lines = ["# ملخص المقارنة العربية الاصطناعية\n",
             "| المحرك | الطبقة | عدد الصور | CER المتوسط | WER المتوسط | الزمن (ms) |",
             "|---|---|---|---|---|---|"]
    for (eng, st), vals in sorted(agg.items()):
        n = len(vals)
        mc = sum(v[0] for v in vals) / n
        mw = sum(v[1] for v in vals) / n
        ms = sum(r["ms"] for r in out_rows
                 if r["engine"] == eng and r["stratum"] == st) / n
        lines.append(f"| {eng} | {st} | {n} | {mc:.3f} | {mw:.3f} | {ms:.0f} |")
    Path("summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
