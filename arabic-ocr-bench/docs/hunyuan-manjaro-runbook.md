# تشغيل HunyuanOCR-1.5 محليًا على Manjaro (ذاكرة 16GB) — عبر llama.cpp

> كل الأوامر أدناه منقولة من الدليل الرسمي `docs/llama_cpp.md` في مستودع
> Tencent-Hunyuan/HunyuanOCR (فُحص يوم 2026-12-01) — مع تعليق عملي لجهازك.
> الترخيص: Tencent Hunyuan Community License — النطاق يشمل سوريا (الاستثناءات:
> الاتحاد الأوروبي والمملكة المتحدة وكوريا الجنوبية فقط)، مع **منع صريح** (القسم 5-b)
> من استخدام المخرجات لتحسين أي نموذج آخر غير Hunyuan ومشتقاته.

## 0) ملخص الموارد قبل التنزيل
- مسار llama.cpp مخصص للأجهزة الشخصية (CPU/GPU استهلاكي/لابتوب) — عكس مسار
  vLLM الرسمي الذي يطلب ~20GB VRAM وGPU واحد على الأقل.
- تقدير للمساحة والذاكرة (حساب مباشر، وليس رقمًا رسميًا): النموذج 1B بمعامل
  f16 ≈ 2GB أوزان + ملف الرؤية mmproj + ذاكرة السياق `--ctx-size 10240` —
  كله يبقى ضمن 16GB RAM بامتياز؛ مساحة القرص ≈ 6GB للأوزان قبل التحويل.
- سرعة CPU x86 ستختلف عن أرقام Apple المعلنة (84→167 t/s decode مع DFlash
  على M5 Pro) — قِس على جهازك باختبار الدخان أدناه قبل أي قرار.

## 1) بناء llama.cpp (نسخة >= b11103 — فيها DFlash مدمج رسميًا)
```bash
git clone https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
# لبطاقة NVIDIA أضف: -DGGML_CUDA=ON
cmake -B build -DLLAMA_BUILD_EXAMPLES=ON
cmake --build ./build --config Release -j
# تحقق من دعم DFlash:
build/bin/llama-server --help | grep -A2 -- --spec-type   # يجب أن يظهر draft-dflash
```

## 2) بيئة التحويل والتنزيل
```bash
uv venv --python 3.12 venv-llamacpp
source venv-llamacpp/bin/activate
uv pip install huggingface_hub transformers torch openai
hf download tencent/HunyuanOCR --local-dir ./HunyuanOCR --exclude "v1.0/*"
```

## 3) التحويل إلى GGUF (ملفان إلزاميان + مسودة اختيارية)
```bash
# أوزان اللغة/المفكك → hyocr-f16.gguf
python3 convert_hf_to_gguf.py --outfile ./HunyuanOCR/hyocr-f16.gguf \
    --outtype f16 ./HunyuanOCR
# أوزان الرؤية → mmproj-hyocr-f16.gguf
python3 convert_hf_to_gguf.py --outfile ./HunyuanOCR/mmproj-hyocr-f16.gguf \
    --outtype f16 --mmproj ./HunyuanOCR
# (اختياري) مسودة DFlash — تسرّع decode ~2× على المخرجات الطويلة:
python3 convert_hf_to_gguf.py --outfile ./HunyuanOCR/hyocr-dflash-bf16.gguf \
    --outtype bf16 --target-model-dir ./HunyuanOCR ./HunyuanOCR/dflash
```

## 4) تشغيل الخادم (OpenAI-compatible على 127.0.0.1)
```bash
# أ) الأساس فقط:
build/bin/llama-server \
    --model "./HunyuanOCR/hyocr-f16.gguf" \
    --mmproj "./HunyuanOCR/mmproj-hyocr-f16.gguf" \
    --host 0.0.0.0 --port 8080 --alias HYVL \
    --ctx-size 10240 --n-predict 4096 -fa on --jinja

# ب) مع DFlash (سرّع decode ~2×، وprefill أبطأ ~17% — الربح للمستندات الكثيفة):
build/bin/llama-server \
    --model "./HunyuanOCR/hyocr-f16.gguf" \
    --mmproj "./HunyuanOCR/mmproj-hyocr-f16.gguf" \
    --spec-draft-model "./HunyuanOCR/hyocr-dflash-bf16.gguf" \
    --spec-type draft-dflash --spec-draft-n-max 15 --parallel 1 \
    --host 0.0.0.0 --port 8080 --alias HYVL \
    --ctx-size 10240 --n-predict 4096 -fa on --jinja
```
> على جهاز 16GB بدون GPU ابدأ بالأساس فقط (أ)، وقِس الزمن قبل تجربة DFlash.
> للصور عالية الدقة يمكن رفع `--batch-size/--ubatch-size` (8192 في اختباراتهم).

## 5) اختبار الدخان الرسمي
```bash
cd llama_cpp && python chat.py   # يرسل أول عينة ocr من 26 صورة تجريبية للخادم
```

## 6) الربط بمنظومتك
- **محول ocr-core (PR #88):** `HunyuanVLMEngine(base_url="http://127.0.0.1:8080/v1", model="HYVL")` — نفس الـalias أعلاه، والفحص الجاهز يستخدم مهلة مسح 5 ثوانٍ (الرقعة 0001).
- **مجموعة المقارنة العربية:** `python3 run_bench.py --corpus corpus --tessdata <مجلد> --hunyuan-url http://127.0.0.1:8080/v1`

## 7) خطان لا يتجاوزان
- **الخصوصية:** الافتراضي loopback فقط؛ أي نقطة نهاية خارجية تتطلب `allow_remote=True` صراحةً — ولا صور مرضى خارج الجهاز دون مراجعة قانونية.
- **التدريب:** مخرجات HunyuanOCR لا تدخل أي fine-tuning لـTrOCR/QARI/أي نموذج آخر
  (القسم 5-b من الترخيص). تصحيح القصاصات في `crops.db` يكون بنصك أنت، لا بمخرجاته.
