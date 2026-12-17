# PROJECT_MAP.md — P09 Prototype v0.1 (N-Team)

> حالة الملف: **مُنفَّذ ومُختبر ذاتياً** (2026-11-27). هذا الملف هو الذاكرة المشتركة: العقود والهيكل والتدفق + الحالة الفعلية بعد التنفيذ.
> لا يحتوي على مفاتيح أو أسرار. المفتاح في `.env` المحلي فقط.

## DECISIONS (إجابات المستخدم — 2026-11-27)

- **Q1 — حاسم:** بروتوتايب **جديد جذرياً** من الصفر؛ لا إعادة استخدام لأي كود قديم. نُفِّذ: حُذف `prototype/` بالكامل، ووُجد `prototype_v01/` بملفات جديدة.
- **Q2 — حاسم (مُعدَّل بطلب المستخدم 2026-11-27/29):** مزوّد LLM **مجاني أونلاين بلا مفتاح** عبر Chat Completions؛ لا Ollama ولا نموذج محلي. نُفِّذ في `llm.py` باستخدام `httpx` مع **تحويل تلقائي** عند المهلة/429/402: الأساسي **Qwen 3.5 9B على OVHcloud** (طلب المستخدم)، ثم Pollinations، ثم apiaifree. كان القرار الأصلي Gemini، لكن حساب Google مُقيَّد (`403 free tier unavailable`) فوافق المستخدم على مزوّد مجاني آخر.
- **Q3 — حاسم:** `repository.py` الجهة الوحيدة التي تفتح SQLite؛ الأدوات الخمس دوال نقية تستقبل Dict/List وتعيد Dict. نُفِّذ.
- **Q4 — افتراض معتمد مؤقتاً:** عند `APPROVED` تُنفَّذ الحركتان (OUT/IN) وتحديث الرصيد في **معاملة واحدة**؛ عند `REJECTED` لا تغيير. لم يُجب عنه صراحةً.
- **Q5 — افتراض معتمد مؤقتاً:** دوران `USER`/`APPROVER` بمبدّل تجريبي في الترويسة؛ صلاحية الاعتماد مُتحقَّق منها أيضاً في الخادم (403).
- **Q6 — افتراض معتمد مؤقتاً:** كل رسائل الأدوات والأخطاء بالعربية.
- **مطلب إلزامي:** `prototype_v01/main.py` ⇒ `python main.py` يهيّئ DB ثم يشغّل Uvicorn على المنفذ 8000. نُفِّذ.

## ASSUMPTIONS (افتراضات صريحة)

1. الهدف إثبات الدورة: سؤال عربي ← وكيل ← أداة ← SQLite ← مسودة ← اعتماد بشري؛ ليس نظام إنتاج.
2. نطاق v0.1: أداتان موصولتان (`smart_balancing`, `contextual_forecast`) وثلاث أدوات مسجّلة معطّلة (`detect_anomalies`, `arrange_fefo`, `choose_storage`)؛ مسودة نقل داخلي واحدة ومسار اعتماد واحد.
3. الأدوات لا تفتح قاعدة البيانات ولا تصل بالشبكة؛ كل البيانات تُمرَّر إليها جاهزة من `repository.py`.
4. الأقسام المعتمدة: `D01` المستلزمات العامة، `D02` الإلكترونيات، `D03` الشحن، `D04` مختبرات الحاسبات. أسماء الأقسام في الكود القديم ملغاة.
5. لا مصادقة كلمات مرور، لا تصدير PDF/Excel، لا لوحات إدارية، لا إدارة شفتات، لا قياس NFR-04 في v0.1.
6. المهلات: 5 ثوانٍ لكل أداة، 20 ثانية للطلب، 5 دورات كحد أقصى للوكيل (NFR-03)؛ عند الفشل رسالة عربية صريحة دون رقم مختلق.

## TECH_STACK (مثبّت ومُثبّت التثبيت)

| الطبقة | الاختيار | الإصدار |
|---|---|---|
| اللغة | Python (`.venv`) | 3.12.3 |
| قاعدة البيانات | SQLite (`sqlite3`) | stdlib، 8 جداول + triggerان |
| الخادم | FastAPI | `fastapi==0.165.0` |
| ASGI | Uvicorn | `uvicorn==0.54.0` |
| التحقق | Pydantic | `pydantic==2.14.4` |
| LLM | مزوّد مجاني أونلاين بلا مفتاح، متوافق مع Chat Completions، مع بدلاء تلقائيين | `httpx==0.29.0`؛ الأساسي Qwen 3.5 9B على OVH (`LLM_MODEL=null`)، ثم Qwen 3.6 27B، Qwen 3.8 27B، Pollinations `openai-fast`، apiaifree `free-ai`؛ قابل للتعديل عبر `LLM_BASE_URL`/`LLM_MODEL` |
| HTTP | httpx | `httpx==0.29.0` |
| البيئة | python-dotenv | `python-dotenv==1.2.4` |
| الاختبار | pytest | `pytest==9.2.0` |
| الواجهة | HTML/CSS/JS مضمّن، RTL، بلا CDN | `#0B2545` + بنفسجي ملكي `#7C3AED` |

## FOLDER_STRUCTURE (الحالة الفعلية على القرص)

```
P09-Inventory-Agent/
├── PROJECT_MAP.md            # هذا الملف
├── .env                      # محلي فقط، مستبعد من Git (إعدادات المزوّد؛ بلا مفتاح مطلوب)
├── .env.example              # قالب بدون قيمة حقيقية
├── .gitignore                # .env, .venv, __pycache__, .pytest_cache, prototype_v01/db/*.db
└── prototype_v01/            # كود جديد بالكامل؛ prototype/ القديم حُذف
    ├── main.py               # نقطة التشغيل: init_db() ثم uvicorn 127.0.0.1:8000
    ├── app.py                # FastAPI: /, /api/health, /api/state, /api/chat, /api/drafts/{id}/review
    ├── agent.py              # حلقة الوكيل (≤5 دورات) + تسجيل التنفيذ + إنشاء المسودة
    ├── llm.py                # مزوّد مجاني أونلاين بلا مفتاح، JSON إجباري، مهلة HTTP
    ├── repository.py         # الجهة الوحيدة التي تفتح SQLite؛ كل القراءة/الكتابة
    ├── tools.py              # 5 دوال نقية + registry + تحقق NFR-01
    ├── db/
    │   ├── schema.sql        # 8 جداول + فهارس
    │   ├── seed.py           # البذرة + trigger-A؛ يُهيّئ قاعدة DB عند أول تشغيل
    │   └── inventory.db      # يُولَّد محلياً، مستبعد من Git
    ├── static/index.html     # صفحة عربية RTL واحدة: محادثة + مسودات + سجل الأدوات
    ├── test_proto.py         # 6 اختبارات ذاتية (DB/trigger، الأدوات، دورة الاعتماد، تحويل أخطاء المزوّد، تنظيف الروابط)
    ├── requirements.txt
    └── README.md
```

> ملاحظة هيكلية: الاختبار في جذر البروتوتايب باسم `test_proto.py` (لا `tests/test_smoke.py`) لأنه المطلب الصريح، وينفَّذ بـ `pytest -q test_proto.py`.

### DATA_MODEL (8 جداول كما نُفِّذت فعلياً)

| الجدول | الحقول الجوهرية |
|---|---|
| `departments` | `id`, `code` UNIQUE (D01..D04), `name`, `description` |
| `items` | `id`, `item_code` UNIQUE, `name`, `department_code` FK, `unit`, `reorder_point`, `reorder_qty`, `abc_class` |
| `batches` | `id`, `batch_code` UNIQUE, `item_code` FK, `remaining_quantity`, `expiry_date` (NULL مسموح), `received_date`, `location_code` FK |
| `stock_movements` | `id`, `movement_type` (`OPENING_BALANCE`/`OUT`/`TRANSFER_OUT`/`TRANSFER_IN`), `item_code` FK, `batch_code` FK, `quantity`, `from_department`, `to_department`, `draft_id` FK nullable, `created_at` |
| `storage_locations` | `id`, `code`, `name`, `department_code` FK, `has_cold`, `safe_for_hazardous`, `is_available` |
| `users` | `id`, `username` UNIQUE, `full_name`, `role` CHECK('USER','APPROVER'), `department_scope` |
| `action_drafts` | `id`, `draft_type` (`TRANSFER_ORDER`), `tool_name`, `payload_json`, `status` CHECK('PENDING','APPROVED','REJECTED') افتراضي `PENDING`, `created_by_user_id` FK, `created_at`, `reviewed_by_user_id` FK, `reviewed_at`, `review_notes` |
| `agent_execution_log` | `id`, `request_id`, `session_id`, `step_number`, `tool_name`, `input_json`, `output_json`, `status`, `duration_ms`, `created_at` |

**Triggeran منفَّذان:**
- `trg_movements_require_approved_draft` (BEFORE INSERT على `stock_movements`): أي حركة غير `OPENING_BALANCE` تحتاج `draft_id` يشير إلى مسودة `APPROVED`، وإلا `RAISE(ABORT)` برسالة عربية.
- `trg_batches_require_approved_movement` (BEFORE UPDATE OF `remaining_quantity` على `batches`): يمنع تعديل الرصيد دون وجود حركة مرتبطة بمسودة معتمدة. أُضيف كحماية ثانية للرصيد (تعديل مقصود على الخطة الأصلية التي كانت تكتفي بـ trigger واحد).

**البذرة:** 4 أقسام، 8 مواقع، 40 مادة، 40 دفعة، 40 حركة افتتاحية + 12 حركة سحب تاريخية (للتوقع)، ومستخدمان: `demo_user` (USER, id=1) و`demo_approver` (APPROVER, id=2).

## API (كما نُفِّذ)

| الطريقة | المسار | الوظيفة |
|---|---|---|
| GET | `/` | صفحة الواجهة RTL |
| GET | `/api/health` | فحص صحي `{status, team, prototype}` |
| GET | `/api/state` | المستخدمون، الأقسام، الأرصدة، المسودات، آخر 100 سجل، KPIs |
| POST | `/api/chat` | `{message, user_id}` ⇒ رد الوكيل + `request_id` + `session_id` + `steps` + `draft_ids` |
| POST | `/api/drafts/{draft_id}/review` | `{reviewer_user_id, decision, notes}`؛ 403 لغير `APPROVER`، 400 لحالة/مسودة غير صالحة |

## SYSTEM_FLOW (كما نُفِّذ)

1. `python main.py` يقرأ `.env`، ينشئ `db/inventory.db` إن لم يكن مهيّئاً، ثم يشغّل Uvicorn على `127.0.0.1:8000`.
2. الواجهة تعرض KPIs والمحادثة والمسودات وسجل الأدوات مباشرة؛ يختار المستخدم `demo_user` أو `demo_approver` من الترويسة (مبدّل تجريبي).
3. `POST /api/chat`: Pydantic يرفض الحقل الفارغ/غير الصحيح؛ `agent.py` ينشئ `request_id`/`session_id`، يقرأ الأرصدة عبر `repository.py`، ويحسب مهلة 20s.
4. `llm.py` يستدعي المزوّد المجاني أونلاين عبر `httpx` بنظام prompt عربي صارم: نطاق المخزون فقط، عدم التخمين، إخراج JSON إجباري إما `answer` أو `tool` بأداة مسجّلة ومفعّلة. أي فشل اتصال/معدل/صيغة ⇒ رسالة عربية **مختصرة** للمستخدم، وتُحفظ التفاصيل التقنية في `output_json` داخل `agent_execution_log` مع الحالة `LLM_ERROR` (لا تظهر تفاصيل المزوّد في المحادثة). تُشال روابط الدعاية من الإجابة النهائية قبل عرضها.
5. أدوات v0.1 تُستدعى في `ThreadPoolExecutor` بمراقبة 5s؛ كل استدعاء يُسجَّل في `agent_execution_log` مع المدخل والمخرج والحالة والزمن (NFR-03).
6. إن أعاد `smart_balancing` مقترح نقل ⇒ `repository.create_draft()` يُنشئ مسودة `PENDING` ويُسجَّل `create_draft`؛ **لا أي تعديل على الرصيد في هذه المرحلة** (NFR-02).
7. الحلقة تتكرر حتى إجابة نهائية أو 5 دورات؛ عند تجاوز الدورات يُسجَّل `MAX_LOOPS_GUARD` وتُعرض رسالة عربية.
8. `APPROVER` يقرر عبر مسار المراجعة؛ الخادم يتحقق من الدور قبل أي كتابة.
9. عند `APPROVED`: في معاملة واحدة تُحدَّث المسودة بـ `reviewed_by_user_id`/`reviewed_at`، وتُدرج حركتا `TRANSFER_OUT`/`TRANSFER_IN` المرتبطتان بـ `draft_id`، ويُحدَّث رصيد الدفعتين. عند `REJECTED`: تُحدَّث المسودة فقط. الـ trigger يمنع أي تعديل غير معتمد.
10. الواجهة تعرض النتيجة فوراً؛ التقرير داخل الصفحة فقط، بلا PDF/Excel.

## SCOPE_GUARD

- **داخل v0.1 (بعد التحديث):** 3 أدوات مفعّلة (`smart_balancing`, `contextual_forecast`, `arrange_fefo`) + أداتان معطّلتان بأمان (`detect_anomalies`, `choose_storage`)، مسودة نقل واحدة، اعتماد/رفض واحد، سجل تنفيذ، تقرير Markdown قابل للحفظ (`/api/report`)، قياس NFR-04 عبر `measure_nfr04.py`، وضع احتياطي (fallback) عند فشل كل مزودي LLM، واجهة RTL.
- **خارج v0.1:** مصادقة كلمات مرور/جلسات حقيقية، تصدير PDF/Excel، لوحات إدارية إنتاجية، تفعيل detect_anomalies/choose_storage فعلياً، أي تعديل رصيد مباشر من الوكيل.

## VERIFICATION (تنفيذ فعلي — 2026-11-27)

- `pip install` للإصدارات المثبّتة أعلاه: نجح؛ `requirements.txt` محدَّث بعد إزالة `google-genai` والاعتماد على `httpx` المثبّت.
- `pytest -q test_proto.py`: **6 passed** (فحص المخطط/البذرة/الـ trigger، مدخلات صحيحة وخاطئة للأدوات مع تعطيل الأدوات الثلاث، دورة الوكيل ← مسودة ← رفض USER ← اعتماد APPROVER ← تحقق الرصيد والحركات والسجل، اختباران لتحويل أخطاء المزوّد إلى رسائل عربية مع بقاء التفاصيل التقنية في السجل، واختبار إزالة روابط الدعاية من الإجابة). استُبدل المزوّد بـ mock داخل الاختبارات لضمان الحتمية.
- `python main.py`: بدأ الخادم بنجاح على `http://127.0.0.1:8000`.
  - `GET /api/health` ⇒ `{"status":"ok","team":"N-Team","prototype":"v0.1"}` (200).
  - `GET /` ⇒ صفحة N-Team RTL (200).
  - `GET /api/state` ⇒ `{items:40, departments:4, low_stock:7}`، مستخدمان (1=USER, 2=APPROVER)؛ `pending_approvals=0` قبل الاختبار الحي و`1` بعد إنشاء المسودة التجريبية رقم 1 ( DB محلي مستبعد من Git ).
  - `POST /api/drafts/1/review` بـ `reviewer_user_id=1` ⇒ **403** مع «فقط APPROVER يملك صلاحية الاعتماد أو الرفض».
  - `POST /api/chat` **حياً بعد التحويل** ⇒ **200** بإجابة عربية فعلية من المزوّد المجاني:
    - سؤال «هل يوجد نقص في كابلات الشبكة؟» ⇒ حدد العجز (3 لفات في D01 مقابل حد 8، و2 في D04 مقابل حد 6) من المزوّد الأساسي، دون أدوات.
    - سؤال مباشر بعده بثوانٍ ⇒ استدعى `contextual_forecast` ونجح عبر المزوّد البديل بعد تجاوز حد Pollinations، ما يثبت التحويل التلقائي.
    - سؤال «شنو دور وكيل المخزون عندكم؟» ⇒ إجابة مباشرة في النطاق دون أدوات، دون تكرار الأرصدة أو روابط دعائية.
  - عند تعذّر المزوّدين معاً تُعرض رسالة عربية مختصرة وتُحفظ التفاصيل التقنية في `LLM_ERROR` فقط؛ لا رقم مختلق.
- فحص المصادر: لا `# TODO`/`pass`/placeholder برمجي (كلمة `placeholder` تظهر فقط كخاصية HTML في حقل الإدخال).

## DECISION_STATUS

| السؤال | الحالة |
|---|---|
| Q1 بناء جديد من الصفر | **محسوم ومنفَّذ** — حُذف `prototype/`، لا كود قديم في `prototype_v01/` |
| Q2 مزوّد النموذج | **محسوم ومنفَّذ** — مزوّد مجاني أونلاين بلا مفتاح عبر `httpx` (تعديل بطلب المستخدم بعد حظر Gemini) |
| Q3 من يقرأ SQLite | **محسوم ومنفَّذ** — `repository.py` فقط + أدوات نقية |
| Q4 أثر الاعتماد | **مؤقت** — معاملة واحدة عند `APPROVED`، لا تغيير عند `REJECTED` |
| Q5 الأدوار | **مؤقت** — USER/APPROVER بمبدّل تجريبي + حماية خادم 403 |
| Q6 لغة الرسائل | **مؤقت** — عربية في الواجهة والأخطاء |
| `main.py` | **مطلوب ومنفَّذ** — نقطة تشغيل البروتوتايب |

## ORPHANS & PENDING

| الصنف | البند | الحالة / المطلوب |
|---|---|---|
| قيد أمني/تصميمي معروف | **هوية المعتمد تأتي من الطلب بلا مصادقة حقيقية** (`reviewer_user_id` يُرسل من العميل). الخادم يتحقق من أن الدور APPROVER فقط، لكنه لا يتحقق من جلسة/كلمة مرور. | مقبول لبروتوتايب v0.1؛ يجب معالجته قبل أي استخدام حقيقي (مصادقة/جلسات). |
|---|---|---|
| حاجز خارجي (مُحلول) | مفتاح `GEMINI_API_KEY` القديم كان يُرجع `403 PERMISSION_DENIED: free tier unavailable` | جُرّبت موديلات مجانية وكلها رجعت نفس الـ 403. أُنشئ مشروع جديد `P09-Inventory-Agent-v01` (`projects/132272828962`) فظهر أولاً بحالة `Free tier` ثم تحوّل إلى `Restricted`، وفشل توليد مفتاح جديد (`The request is suspicious`) ⇒ الحظر على مستوى حساب Google/IP. **الحل المطبَّق:** استبدال Gemini بمزوّد مجاني بلا مفتاح، والمحادثة الحية تعمل الآن (انظر VERIFICATION). `.env` ما زال يحوي المفتاح القديم لكن الكود لم يعد يقرأه. |
| تبعية خارجية | خمس نقاط نهاية مجانية بلا مفتاح | الأساسي Qwen 3.5 9B على OVH (تعرّض لـ 429 مستمر من IP الجهاز)، فأُضيف نسخ احتياطية من عائلة Qwen: 3.6 27B و3.8 27B، ثم Pollinations (~طلب/30 ثانية/IP)، ثم apiaifree (طلب/ثانية، 10,000/يوم). `llm.py` يجرب التالي تلقائياً عند مهلة 6–10 ثوانٍ أو HTTP 402/429/5xx. إن تعذّر الجميع تُعرض رسالة عربية مختصرة والتفاصيل في السجل فقط. |
| طلب المستخدم | «كوين سبعة» ⇒ Qwen 3.5 9B | ما وُجد Qwen 7B متاح بلا مفتاح؛ المستخدم اختار **Qwen 3.5 9B على OVHcloud**، فصار المزوّد الأساسي بعد موافقته. |
| جودة الرد | المزوّد أحياناً يُعيد قائمة الأرصدة كاملة أو روابط دعائية داخل JSON | عولج بـ: تعليم صريح في `SYSTEM_PROMPT` بعدم إعادة القائمة، وإزالة روابط `http(s)` من `reply` في `parse_agent_json`، وإعادة محاولة واحدة عند JSON غير صالح مع تسجيل `INVALID_JSON`. تحقّق حيّاً على سؤال عام وسؤال نقص. |
| افتراضات | Q4/Q5/Q6 لم يُجَب عليها صراحةً | تأكيد المستخدم أو تعديلها إن رغب. |
| Git | `prototype/` محذوفة (تغييرات `D` في Git) وملفات `prototype_v01/` + `.env.example` + `PROJECT_MAP.md` غير مُودعة | لم يُنشأ commit؛ لا توجد التزامات جديدة حتى الآن. `.env` و`inventory.db` مستبعدان. |
| إضافات مقصودة | trigger ثانٍ على `batches.remaining_quantity` | أُضيف لحماية الرصيد؛ الخطة الأصلية ذكرت trigger واحداً فقط. |
| تأجيل | لا مصادقة كلمات مرور، لا أدوار وظيفية خمسة، لا PDF/Excel، لا NFR-04، لا FEFO/شذوذ/تخزين فعلي | خارج نطاق v0.1 صراحةً. |
| تفاصيل تقنية | مهلة الأداة ترفع `TimeoutError` في الخيط وتُسجَّل `TIMEOUT` لكن الخيط قد يبقى قيد التشغيل لحظياً | مقبول في v0.1؛ يُحسَّن في إصدار لاحق إن لزم. |
| ملفات مولّدة | `__pycache__/` و`.pytest_cache/` و`inventory.db` | مولّدة محلياً؛ `__pycache__` و`.pytest_cache` مستبعدة من Git الآن، و`inventory.db` مستبعد كذلك. لا حاجة لحذفها للتشغيل. |
