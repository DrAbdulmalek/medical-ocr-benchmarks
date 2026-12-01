# مجموعة المقارنة العربية الموحدة (اصطناعية) — arabic-ocr-bench

مولّد صور عربية بأرضيات معلومة + عدّاء مقارنة بين محركات OCR بمقاييس
CER/WER — جاهز لاستقبال HunyuanOCR عند تشغيله محليًا (دليل Manjaro المرفق).

## الطبقات الأربع (10 صور لكل طبقة)
| الطبقة | المحاكاة |
|---|---|
| printed_clean | جمل عربية مطبوعة نظيفة |
| printed_noisy | نفسها مع حبيبات/ضجيج/ميلان خفيف |
| mixed_ar_en | أسطر مختلطة عربي/لاتيني مع جرعات رقمية |
| med_names | أسماء أدوية عربية بتركيزاتها |

## الاستخدام
```bash
python3 make_corpus.py                      # توليد corpus/ (seed ثابت = قابل للتكرار)
python3 run_bench.py --corpus corpus --tessdata /مسار/tessdata   # stub + tesseract
# عند تشغيل llama-server (دليل Manjaro):
python3 run_bench.py --corpus corpus --tessdata /مسار/tessdata \
    --hunyuan-url http://127.0.0.1:8080/v1
```
المخرجات: `results.csv` (لكل صورة × محرك) و`summary.md` (الأوساط لكل طبقة).

## نتائج التحقق هنا (tesseract ara+eng — tessdata_best)
| المحرك | الطبقة | CER | WER | ms |
|---|---|---|---|---|
| stub-oracle | الكل | 0.000 | 0.000 | 0 |
| tesseract(ara+eng) | med_names | **0.000** | 0.000 | 171 |
| tesseract(ara+eng) | mixed_ar_en | 0.265 | 0.473 | 394 |
| tesseract(ara+eng) | printed_clean | 0.324 | 0.398 | 194 |
| tesseract(ara+eng) | printed_noisy | 0.474 | 0.648 | 261 |

## صدق القياس وحدوده
- `stub-oracle` يثبت أن العدّادات تُرجع 0 لنص مطابق تمامًا.
- WER هنا على مستوى تسلسل الكلمات (لا حروف) — لذلك WER ≥ CER دائمًا.
- الرسم العربي سليم التشكيل والاتجاه (raqm عند توفره، وإلا reshaper+bidi) —
  تحقق بصريًا من العينات بعد إصلاح مشكلتي القص الأفقي والتشكيل المزدوج.
- **حدود صريحة:** خط DejaVu ليس خط اليد الطبي العربي؛ هذه الأرقام تثبت
  عمل الأداة، والقياس الحقيقي يتطلب عيناتك الفعلية وHunyuan على جهازك.
