# خطة التنسيق والدمج والتطوير للمحفظة الكاملة (CONSOLIDATION PLAN)

> المصدر: جلسة Gemini ‏2026-11-30 — تحليل المنظومة بعد فحص كل المستودعات
> محليًا (النص الفني فقط؛ مكمّل لـ`knowledge/gemini-2026-12-01/` القائم).

## أولًا: خريطة المعمارية (Architecture Mapping)

المنظومة «نظام بيئي» متداخل وليست مشاريع منفصلة:

1. **نواة النظام الطبي (Medical Core)**: `omni-medical-suite` (الرائد الذي
   يربط كل شيء)، `arabic-handwriting-ocr-toolkit` (مختبر R&D لنماذج الخط
   العربي — Python/TrOCR: تطبيقات لوسم البيانات، تدريب النماذج، معاينة
   النتائج)، `Faris-DICOM-Studio` (الصور الإشعاعية — CMake/C++)،
   `medical-translation-intake` و`dictionaries-csv` (بنية البيانات والقواميس).
2. **المنصة الذكية للإنتاجية**: `intelli-file-manager` — واجهة التعامل مع
   الملفات محليًا مع دمج تقنيات RAG وتصنيف وبحث محلي دون إنترنت.
3. **الحوكمة وأمان الوكلاء**: `correction-package` — «الدستور البرمجي»
   لاتفاقيات الأمان P0/P1 التي تضمن سلامة عمل الوكلاء الأذكياء.
4. **أدوات النظام**: `manjaro-care` / `manjaro-doctor` (PKGBUILD + أدوات GUI
   لصيانة Manjaro/Arch)، وأدوات المجلد العامة (`repo_sync.py`,
   `discover_and_stage.py`, `intelli-file-manager.bundle`).
5. **متخصصات ثانوية**: `wine-ecosystem-watch`، `tg-campaign-toolkit` /
   `telegram-tools`، `radiology-dataset-registry`، `مشاريع_سابقة` (أرشيف).

## ثانيًا: خطة التنسيق والتجميع (Consolidation)

الهدف: فصل الطبقات القابلة لإعادة الاستخدام عن التطبيقات وأرشفة المكرر —
**ليس** دمج كل شيء في مستودع واحد ضخم. المبادئ الحاكمة: إثبات قبل الادعاء،
اختبارات قبل الدمج، تتبع المصدر.

- **طبقة النواة المشتركة**: يبقى `ocr-core` مسؤولًا عن المعالجة المسبقة
  والتقطيع واستدعاء المحركات وتقييم CER، و`translation-core` للأساسيات
  القابلة لإعادة الاستخدام. دمج/أرشفة المستودعات القديمة المكررة للـOCR بعد
  نقل ما نفع إلى `ocr-core` أو `omni-medical-suite`.
- **طبقة البيانات والتدريب والمعايير**: بيانات التدريب والمراجعة
  (SQLite+FTS5، MobiDB، train/val) في مسار التدريب
  (`omni-ocr-training-db` / `medical-ocr-training-hub`)؛ المقارنات والنتائج
  في `medical-ocr-benchmarks`؛ المعاجم المتوازية في `arabic-medical-glossary`
  و`dictionaries-csv` كمصدر موحد لـ`translation-core` و`medical-translation-bot`.
- **طبقة التطبيقات وأدوات النظام**: `omni-medical-suite` منظومة تجميع؛
  `intelli-file-manager` أداة مستقلة آمنة (dry-run/apply/undo/SHA-256)؛
  `manjaro-care` لصيانة النظام.
- **أولوية فورية — تدقيق الأسرار**: فحص الملفات و`git log` للتأكد من خلوّ
  أي مستودع من مفاتيح وصول أو بيانات شخصية (التزام `SECURITY_NOTES.md`
  والمسارات fail-closed).

### خطة التطوير المرقمة (Engineering Roadmap)
1. تدقيق الأمان وفحص الأسرار والسجلات — أولوية فورية.
2. توحيد البنية والاختبارات (بنية واضحة + `tests/` + GitHub Actions عند كل
   push/PR) — المرحلة 1.
3. إكمال خط أنابيب OCR (البيانات → SQLite → TrOCR) ببدء عينة صغيرة قبل
   التوسع — المرحلة 2.
4. أرشفة المكررات وتحديث جدول المشاريع في `DrAbdulmalek/README.md` — المرحلة 3.

## ثالثًا: خريطة الدمج والتحسين الرباعية (Integration Roadmap)

| المرحلة | المدة | المحتوى |
|---|---|---|
| 1. توحيد الحوكمة والأدوات | شهر 1 | تعميم بروتوكولات أمان `correction-package` على كل المشاريع + توحيد تنسيق `AI_WORKLOG.md` |
| 2. استخلاص المكتبات المشتركة | شهر 2 | استخراج `scanner_fixer` و`medical-nlp` من `omni-medical-suite` كمكتبات مستقلة؛ منع الازدواجية (DRY) بعد محاولات دمج سابقة في Termux |
| 3. التكامل الوظيفي العميق | شهر 3–6 | نقل أبحاث `handwriting-ocr-toolkit` إلى خط إنتاج `omni`؛ تفعيل «الموديول الطبي» في `intelli-file-manager` كمتصفح رسمي لملفات `omni`؛ ربط `Faris-DICOM-Studio` بعرض صور الأشعة من سجل المريض |
| 4. الأتمتة (DevOps) | مستمر | قوالب GitHub Actions موحدة (Linter, Tests, AppImage Build) + تعميم تجربة AppImage الناجحة |

## تجميع محلي قبل الرفع (من المحادثة)

```bash
mkdir -p ~/repo_staging/intelli-file-manager/.github/workflows
mkdir -p ~/repo_staging/medical-ocr-trainer
# الملفات إلى مجلداتها المخصصة ثم: git status داخل كل مستودع للتأكد من المسارات
# (مثل .github/workflows/tests.yml وليس مكررًا داخل مجلد فرعي) والاختبارات قبل الدفع
```
