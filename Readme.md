حقك مصطفى، بالصورتين مبين ليش صار شكلها مو مرتب:

* بالصورة الأولى (العربي): الأوامر صايرة كـ `inline code` بوسط جملة RTL، فالمتصفح يخلط ترتيبها مع كلمة "ثم".
* بالصورة الثانية (الإنجليزي): ماكو بلوك كود حقيقي (`````)، صايرة سطرين مفصولين بمسافتين فـ GitHub يعرضهن ككبسولات مبعثرة.



الحل النظيف على GitHub: نخلي **مربع كود واحد مرتب** بكل قسم، وبـ **العربي** نعزله بـ `<div dir="ltr">` حتى يبقى الأمر يسار-إلى-يمين بدون أي خربطة.

انسخ هذا الـ `README.md` الكامل (ماكو أي ````` خارجي يغلفه حتى لا يتسرّب):

# ⚡ WINDOWS HELPER RAM IGPU (Pro Edition)

A lightweight, free, and safe Windows optimization utility designed to clean RAM, boost integrated graphics (iGPU) and NVIDIA/AMD GPUs, and manage startup apps, services, and system files.

## ✨ Key Features

* ⚡ **Full System Boost:** One-click RAM cleanup, CPU tuning, and 0.5ms system timer optimization.
* 🧠 **CPU & RAM Management:** Trim unused working sets via Win32 `EmptyWorkingSet` and enable Auto-RAM mode.
* 🎮 **iGPU & VRAM Optimization:** Raise GPU scheduling priority, enable HAGS, and tune dedicated VRAM for Intel iGPUs.
* ◆ **NVIDIA & AMD Tweaks:** Max power/low-latency profiles for NVIDIA and ULPS disablement for steadier frame pacing on AMD.
* 🛠️ **System & Disk Tools:** Safe `%TEMP%` cleanup, startup manager, uninstaller, and non-essential service controls.
* ❖ **Customization (Settings):** Arabic & English support, multiple themes, Glassmorphism styling, and interactive click sounds.

## 🛡️ 100% Safe & Open Source

1. **Fully Open Source:** The source code (`win_booster.py`) is available for full review and inspection.
2. **Personal Files Untouched:** Cleanup is strictly limited to working sets and `%TEMP%`.
3. **No Telemetry or Data Collection:** Runs locally offline with zero external connections.
4. **Official Windows Interfaces:** Relies on standard Windows APIs and utilities (`Win32 API`, `powercfg`, `sc`, `SFC`).

## 🚀 How to Run

### Option 1: Prebuilt Executable (EXE)

1. Download `WINDOWS HELPER RAM IGPU.exe` from **Releases**.
2. Run as Administrator for full optimization privileges.

### Option 2: Run from Source (Python)

```bash
pip install psutil
python win_booster.py

```

## 👨‍💻 Developer & Contact

* **Developer:** mustafadev
* **Telegram:** [https://t.me/mustafa20052005](https://www.google.com/search?q=https://t.me/mustafa20052005)

---

# ⚡ WINDOWS HELPER RAM IGPU (Pro Edition)

أداة احترافية خفيفة ومجانية لتحسين وتسريع نظام Windows، تنظيف الذاكرة العشوائية (RAM)، تعزيز أداء الكرت المدمج (iGPU) وكروت NVIDIA / AMD، وإدارة البرامج والخدمات بأمان تام.

## ✨ المميزات الرئيسية

* ⚡ **تسريع شامل بضغطة واحدة (Full System Boost):** تنظيف الرام، تحسين المعالج، وضبط مؤقت النواة (0.5ms).
* 🧠 **إدارة المعالج والرام (CPU & RAM):** تفريغ الذاكرة غير المستخدمة عبر Win32 `EmptyWorkingSet`، وتفعيل وضع الرام التلقائي (Auto-RAM).
* 🎮 **تحسين الكرت المدمج (iGPU & VRAM):** رفع أولوية الكرت، تفعيل HAGS، وزيادة VRAM المخصص لكروت Intel.
* ◆ **تعديلات حصرية لكروت NVIDIA & AMD:** تفعيل أقصى طاقة وتقليل التأخير لكروت NVIDIA، وتعطيل ULPS لتثبيت الفريمات لكروت AMD.
* 🛠️ **إدارة النظام (System & Disk):** تنظيف الملفات المؤقتة (`%TEMP%`) بأمان، مدير بدء التشغيل، أداة إلغاء تثبيت البرامج، وإيقاف خدمات ويندوز غير الضرورية.
* ❖ **تخصيص كامل (Settings):** دعم اللغتين العربية والإنجليزية، ثيمات متعددة، الميزة الزجاجية (Glassmorphism)، وأصوات نقر تفاعلية.

## 🛡️ إثبات الأمان 100%

1. **مفتوح المصدر بالكامل:** الكود المصدري (`win_booster.py`) متاح للمراجعة والفحص بالكامل.
2. **لا يمس ملفاتك الشخصية:** التنظيف يقتصر على الذاكرة العشوائية ومجلد `%TEMP%` فقط.
3. **بدون اتصال مشبوه أو جمع بيانات:** البرنامج يعمل محلياً بالكامل ولا يرسل أي بيانات خارج جهازك.
4. **أدوات ويندوز الرسمية فقط:** يعتمد على أوامر وواجهات نظام ويندوز القياسية (`Win32 API`، `powercfg`، `sc`، `SFC`).

## 🚀 طريقة التشغيل

### الطريقة الأولى: تشغيل الملف الجاهز (EXE)

1. حمّل ملف `WINDOWS HELPER RAM IGPU.exe` من قسم **Releases**.
2. يُفضّل تشغيله كمسؤول (**Run as Administrator**) للحصول على كامل الصلاحيات.

### الطريقة الثانية: التشغيل من الكود المصدري (Python)

```bash
pip install psutil
python win_booster.py

```

## 👨‍💻 المطور والتواصل

* **تطوير:** mustafadev
* **تيليجرام:** [https://t.me/mustafa20052005](https://www.google.com/search?q=https://t.me/mustafa20052005)
