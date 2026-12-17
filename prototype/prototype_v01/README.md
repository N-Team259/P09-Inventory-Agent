# 📦 P09 - Autonomous Inventory Tracking Agent

نظام إدارة مخزون ومخازن مدعوم بالذكاء الاصطناعي، يعمل **بالكامل محلياً** عبر **Ollama** (النموذج المفضّل `qwen2.5`)، مع **FastAPI** و**SQLite** ولوحة تحكم **Tailwind CSS**. لا يحتاج مفتاح API خارجي ولا اتصالاً بالإنترنت.

## 📁 Repository Structure
- `prototype/` — Complete working prototype containing the database layer (`database/`), AI tools (`agent/`), FastAPI server & Tailwind UI (`app/`), and `requirements.txt`.

## 🚀 Quick Start
1. ثبّت Ollama وشغّله ثم حمّل نموذجاً محلياً (إن لم يكن موجوداً):
   ```bash
   ollama pull qwen2.5:3b   # أو qwen2.5:7b
   ollama serve             # إن لم يكن Ollama يعمل بالفعل
   ```
2. `cd prototype`
3. `python3 -m venv .venv && source .venv/bin/activate`
4. `pip install -r requirements.txt`
5. `uvicorn app.server:app --reload --port 8000` — عند أول تشغيل تُنشأ قاعدة البيانات وتُملأ تلقائياً بـ 44 مادة.
6. افتح `http://127.0.0.1:8000` وسجّل الدخول بأحد الحسابات التجريبية (كل الهويات والمعرّفات أدناه **وهمية** ولا تمثل أشخاصاً حقيقيين):

   | المستخدم | كلمة المرور | الاسم المعروض | الدور |
   |---|---|---|---|
   | `manager_demo` | `DemoMgr@1234` | `Manager_Demo` | MANAGER (اعتماد/رفض) |
   | `labuser_demo` | `DemoLab@1234` | `LabUser_Demo` | OPERATOR / COMP_LABS |
   | `colduser_demo` | `DemoCold@1234` | `ColdUser_Demo` | OPERATOR / REFRIGERATION |
   | `ecomuser_demo` | `DemoEcom@1234` | `EcomUser_Demo` | OPERATOR / ECOMMERCE |
   | `tradeuser_demo` | `DemoTrade@1234` | `TradeUser_Demo` | OPERATOR / GEN_TRADE |

   كما يمكن الضغط على أي بطاقة في صفحة الدخول لتعبئة بياناتها تلقائياً.

## 🛠️ ملاحظات
- لإعادة البيانات الأصلية في أي وقت: `python3 database/db_manager.py` أو اضغط «↻ تصفير البيانات» من الواجهة.
- تواريخ الدفعات والمواسم تُحسب نسبياً من تاريخ التشغيل، لذا تبقى سيناريوهات FEFO والتنبؤ صالحة دائماً.
- التقرير النصي متاح على `/api/export-report` ويمكن تصفيره حسب القسم عبر `?dept_scope=COMP_LABS` (افتراضياً `ALL`).
