# main.py
import os
import json
import base64
import io
import flet as ft
import qrcode
from PIL import Image
from datetime import datetime
from urllib.parse import quote
from database import DatabaseManager
from utils import ar, MONTHS, get_target_month
from pdf_generator import generate_qr_pdf

# هوية بصرية موحدة - أخضر زمردي ودرجات محايدة
PINK = "#0F766E"       # اللون الأساسي
PURPLE = "#115E59"     # اللون الثانوي
GREEN = "#16A34A"
RED = "#DC5252"
AMBER = "#D97706"
BLUE = "#2563A8"
BG = "#F3F7F6"
CARD_BG = "#FFFFFF"
TEXT_DARK = "#172B2A"
TEXT_MUTED = "#718381"

def make_qr_data_url(data, size=280):
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    img = img.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"

def main(page: ft.Page):
    page.title = "Darsy-Print | إدارة الطلاب والطباعة"
    page.bgcolor = BG
    page.padding = 0
    page.rtl = True
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=PINK)
    
    db = DatabaseManager()
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    def get_selected_period():
        default_month, default_year = get_target_month()
        try:
            month = int(db.get_setting('selected_month', default_month))
            year = int(db.get_setting('selected_year', default_year))
            if month < 1 or month > 12:
                month = default_month
            if year < 2000 or year > 2200:
                year = default_year
            return month, year
        except (TypeError, ValueError):
            return default_month, default_year

    def save_selected_period(month, year):
        db.set_setting('selected_month', int(month))
        db.set_setting('selected_year', int(year))

    def make_header(title, color=PINK, back=None, actions=None):
        ctrls = []
        if back:
            ctrls.append(ft.IconButton(
                ft.Icons.ARROW_FORWARD, icon_color="white",
                tooltip=ar("رجوع"), on_click=back
            ))
        ctrls.append(ft.Text(
            ar(title), size=19, weight=ft.FontWeight.BOLD,
            color="white", expand=True, max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ))
        if actions:
            ctrls.extend(actions)
        return ft.Container(
            content=ft.Row(ctrls, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=color,
            padding=ft.Padding.symmetric(horizontal=14, vertical=13),
            shadow=ft.BoxShadow(
                blur_radius=12, spread_radius=0,
                color=ft.Colors.with_opacity(0.13, "#123B37"),
                offset=ft.Offset(0, 3),
            ),
        )

    def snack(msg, color=GREEN):
        s = ft.SnackBar(content=ft.Text(ar(msg), color="white"), bgcolor=color)
        page.overlay.append(s)
        s.open = True
        page.update()

    # LOGIN
    def show_login():
        page.views.clear()
        pw = ft.TextField(label=ar("كلمة المرور"), password=True, can_reveal_password=True, width=350, text_align=ft.TextAlign.CENTER, border_color=PINK)
        err = ft.Text("", color=RED, size=13)
        def do_login(e):
            if pw.value == "12345": show_home()
            else:
                err.value = ar("كلمة المرور غلط")
                page.update()
        pw.on_submit = do_login
        page.views.append(ft.View(route="/login", bgcolor=BG, padding=0, vertical_alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(content=ft.Column([
                ft.Container(
                    content=ft.Icon(ft.Icons.SCHOOL_ROUNDED, size=54, color="white"),
                    width=92, height=92, bgcolor=PINK, border_radius=28,
                    alignment=ft.Alignment(0, 0),
                ),
                ft.Container(height=8), ft.Text(ar("مدير درس أبلة ولاء"), size=27, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                ft.Text(ar("إدارة أسهل • متابعة أدق • نتائج أفضل"), size=13, color=TEXT_MUTED),
                ft.Container(height=16), pw, err, ft.Container(height=8),
                ft.Button(content=ft.Text(ar("دخول"), size=18, color="white"), bgcolor=PINK, width=350, height=55, on_click=do_login, style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12))),
                ft.Container(height=8), ft.Text(ar("كلمة المرور: 12345"), size=11, color=TEXT_MUTED),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=7), padding=30, bgcolor=CARD_BG, border_radius=24, width=430, shadow=ft.BoxShadow(blur_radius=28, spread_radius=1, color=ft.Colors.with_opacity(0.12, "#123B37"), offset=ft.Offset(0, 8)))
        ]))
        page.update()

    # SETTINGS - اختيار الشهر والسنة التي تعتمد عليها صفحات التطبيق
    def show_settings():
        page.views.clear()
        current_month, current_year = get_selected_period()
        month_picker = ft.Dropdown(
            label=ar("شهر عرض البيانات"),
            value=str(current_month),
            options=[ft.dropdown.Option(str(i), MONTHS[i-1]) for i in range(1, 13)],
            expand=True,
            border_color=PINK,
        )
        year_values = set(range(datetime.now().year - 5, datetime.now().year + 11))
        year_values.update(db.get_payment_years())
        year_values.add(current_year)
        year_picker = ft.Dropdown(
            label=ar("سنة عرض البيانات"),
            value=str(current_year),
            options=[ft.dropdown.Option(str(y)) for y in sorted(year_values)],
            expand=True,
            border_color=PINK,
        )
        def save_period(e):
            try:
                month = int(month_picker.value)
                year = int(year_picker.value)
                if month not in range(1, 13) or year < 2000 or year > 2200:
                    raise ValueError
                save_selected_period(month, year)
                snack(f"تم حفظ فترة العرض: {MONTHS[month-1]} {year}")
                show_home()
            except Exception:
                snack("اختر شهرًا وسنة صحيحين", RED)
        page.views.append(ft.View(
            route="/settings", bgcolor=BG, padding=0,
            controls=[
                make_header("إعدادات عرض البيانات", PINK, back=lambda e: show_home()),
                ft.Container(content=ft.Column([
                    ft.Container(content=ft.Column([
                        ft.Icon(ft.Icons.TUNE_ROUNDED, size=42, color=PINK),
                        ft.Text(ar("الفترة المعتمدة في التطبيق"), size=18, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                        ft.Text(ar("اختر الشهر والسنة لمعرفة من دفع ومن لم يدفع. سيتم تطبيق الاختيار على الرئيسية والطلاب والتقارير والطباعة، مع الاحتفاظ بسجلات الشهور الأخرى كما هي."), size=12, color=TEXT_MUTED),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=9), bgcolor=CARD_BG, padding=18, border_radius=18),
                    month_picker,
                    year_picker,
                    ft.Container(content=ft.Row([
                        ft.Icon(ft.Icons.INFO_OUTLINE, color=BLUE),
                        ft.Text(ar(f"الفترة المحفوظة حاليًا: {MONTHS[current_month-1]} {current_year}"), size=12, color=BLUE, expand=True),
                    ]), bgcolor="#DBEAFE", padding=12, border_radius=12),
                    ft.Button(ar("حفظ وتطبيق على كل الصفحات"), icon=ft.Icons.SAVE, bgcolor=PINK, color="white", height=50, on_click=save_period),
                    ft.Button(ar("إلغاء"), on_click=lambda e: show_home(), height=44),
                ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True), padding=18, expand=True)
            ]
        ))
        page.update()

    # HOME
    def show_home():
        page.views.clear()
        tm, ty = get_selected_period()
        st = db.get_all_students()
        paid = db.get_paid_student_ids(tm, ty)
        total, p = len(st), len(paid)
        u, pct = total - p, int(p / max(total, 1) * 100)

        def stat(icon, lbl, val, col):
            return ft.Container(
                content=ft.Column([
                    ft.Text(icon, size=23),
                    ft.Text(str(val), size=25, weight=ft.FontWeight.BOLD, color=col),
                    ft.Text(ar(lbl), size=11, color=TEXT_MUTED),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=3),
                padding=14, bgcolor=CARD_BG, border_radius=18, expand=True,
                shadow=ft.BoxShadow(
                    blur_radius=10, color=ft.Colors.with_opacity(0.045, "#123B37"),
                    offset=ft.Offset(0, 3),
                ),
            )
        def abtn(icon, lbl, col, cb):
            return ft.Container(
                content=ft.Column([
                    ft.Container(
                        content=ft.Icon(icon, size=25, color=col),
                        width=48, height=48, bgcolor="#FFFFFF",
                        border_radius=16, alignment=ft.Alignment(0, 0),
                    ),
                    ft.Text(ar(lbl), size=12, color="white", weight=ft.FontWeight.BOLD),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
                bgcolor=col, padding=12, border_radius=18, expand=True,
                on_click=cb, ink=True,
                shadow=ft.BoxShadow(
                    blur_radius=9, color=ft.Colors.with_opacity(0.10, col),
                    offset=ft.Offset(0, 3),
                ),
            )

        def do_export(e):
            try:
                name = f"walaa_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
                candidates = ["/storage/emulated/0/Download", os.path.expanduser("~/storage/downloads"), os.path.expanduser("~")]
                target_dir = next((p_ for p_ in candidates if os.path.exists(p_)), os.path.expanduser("~"))
                path = os.path.join(target_dir, name)
                ok, msg = db.export_db(path)
                snack(f"✅ تم التصدير\n{path}" if ok else f"❌ {msg}", GREEN if ok else RED)
            except Exception as ex: snack(f"❌ خطأ: {ex}", RED)

        def on_import_result(e: ft.FilePickerResultEvent):
            if not e.files: return
            path = e.files[0].path
            try:
                ok, msg, errors = db.import_db(path)
                snack(msg if ok else f"خطأ: {msg}", GREEN if ok else RED)
                if ok: show_home()
            except Exception as ex: snack(f"❌ {ex}", RED)
        file_picker.on_result = on_import_result

        import_btn = ft.Container(content=ft.Column([ft.Icon(ft.Icons.UPLOAD_FILE, size=24, color="white"), ft.Text(ar("استيراد .db"), size=13, color="white", weight=ft.FontWeight.BOLD)], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4), bgcolor=BLUE, padding=14, border_radius=14, expand=True, action=ft.PickFiles(file_picker, allow_multiple=False, allowed_extensions=["db"]), ink=True)
        export_btn = ft.Container(content=ft.Column([ft.Icon(ft.Icons.DOWNLOAD, size=24, color="white"), ft.Text(ar("تصدير .db"), size=13, color="white", weight=ft.FontWeight.BOLD)], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4), bgcolor=GREEN, padding=14, border_radius=14, expand=True, on_click=do_export, ink=True)

        page.views.append(ft.View(route="/home", bgcolor=BG, padding=0, controls=[
            make_header("مدير درس أبلة ولاء", PINK, actions=[
                ft.IconButton(ft.Icons.TUNE, icon_color="white", tooltip=ar("الإعدادات"), on_click=lambda e: show_settings()),
                ft.IconButton(ft.Icons.EXIT_TO_APP, icon_color="white", on_click=lambda e: show_login())
            ]),
            ft.Container(content=ft.Column([
                ft.Text(ar("💾 قاعدة البيانات"), size=16, weight=ft.FontWeight.BOLD, color=TEXT_DARK), ft.Container(height=4), ft.Row([import_btn, export_btn], spacing=10), ft.Container(height=16),
                ft.Container(content=ft.Column([ft.Text(ar("شهر عرض ومتابعة المدفوعات"), size=13, color=BLUE), ft.Text(ar(f"{MONTHS[tm-1]} {ty}"), size=22, weight=ft.FontWeight.BOLD, color=BLUE)], spacing=2), padding=14, bgcolor="#DBEAFE", border_radius=14), ft.Container(height=8),
                ft.Row([stat("👥", "الطلاب", total, PINK), stat("✅", "دفعوا", p, GREEN)], spacing=8), ft.Row([stat("❌", "لم يدفعوا", u, RED), stat("📊", "النسبة", f"{pct}%", PURPLE)], spacing=8), ft.Container(height=16),
                ft.Text(ar("⚡ إجراءات سريعة"), size=16, weight=ft.FontWeight.BOLD, color=TEXT_DARK), ft.Container(height=4),
                ft.Row([abtn(ft.Icons.PEOPLE, "الطلاب", PURPLE, lambda e: show_students()), abtn(ft.Icons.ADD, "إضافة", PINK, lambda e: show_add_student()), abtn(ft.Icons.QR_CODE_SCANNER, "مسح QR", GREEN, lambda e: show_scanner())], spacing=8),
                ft.Row([abtn(ft.Icons.PRINT, "طباعة", AMBER, lambda e: show_printer()), abtn(ft.Icons.BAR_CHART, "تقارير", BLUE, lambda e: show_reports()), abtn(ft.Icons.ARROW_BACK, "خروج", TEXT_MUTED, lambda e: show_login())], spacing=8),
                ft.Row([abtn(ft.Icons.CALENDAR_MONTH, "جدول الحصص", BLUE, lambda e: show_schedule()), abtn(ft.Icons.PAYMENTS, "تحصيل اليوم", GREEN, lambda e: show_daily_income())], spacing=8),
            ], spacing=7, scroll=ft.ScrollMode.AUTO, expand=True), padding=18, expand=True)
        ]))
        page.update()

    # DAILY INCOME - المدفوعات التي سُجلت اليوم وإجمالي التحصيل اليومي
    def show_daily_income():
        page.views.clear()
        payments = db.get_today_payments()
        summary = db.get_today_revenue()
        total_amount = float(summary.get("revenue", 0) or 0)
        payment_count = int(summary.get("payment_count", 0) or 0)
        unique_students = int(summary.get("unique_students", 0) or 0)
        today_label = datetime.now().strftime("%Y-%m-%d")

        def daily_metric(label, value, color, icon):
            return ft.Container(
                content=ft.Column([
                    ft.Icon(icon, color=color, size=23),
                    ft.Text(str(value), size=21, weight=ft.FontWeight.BOLD, color=color),
                    ft.Text(ar(label), size=11, color=TEXT_MUTED),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=5),
                bgcolor=CARD_BG, padding=12, border_radius=14, expand=True,
            )

        payment_cards = []
        for item in payments:
            try:
                paid_time = datetime.fromisoformat(str(item.get("paid_at", "")).replace("Z", "+00:00"))
                if paid_time.tzinfo is not None:
                    from datetime import timezone
                    paid_time = paid_time.astimezone().replace(tzinfo=None)
                time_label = paid_time.strftime("%I:%M %p")
            except Exception:
                time_label = ""
            payment_cards.append(ft.Container(
                content=ft.Row([
                    ft.Container(content=ft.Icon(ft.Icons.PERSON, color=GREEN, size=22),
                                 bgcolor="#DCFCE7", padding=10, border_radius=12),
                    ft.Column([
                        ft.Text(ar(str(item.get("name", "طالب"))), weight=ft.FontWeight.BOLD,
                                color=TEXT_DARK, size=14),
                        ft.Text(ar(f"{item.get('grade', '—')} • كود {item.get('code', '—')}"),
                                color=TEXT_MUTED, size=10),
                        ft.Text(ar(f"وقت التسجيل: {time_label}"), color=TEXT_MUTED, size=10),
                    ], spacing=3, expand=True),
                    ft.Text(ar(f"{float(item.get('amount', 0) or 0):,.2f} جنيه"),
                            color=GREEN, weight=ft.FontWeight.BOLD, size=13),
                ], spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor=CARD_BG, padding=12, border_radius=13,
            ))

        content_controls = [
            ft.Container(content=ft.Column([
                ft.Text(ar("إجمالي أرباح اليوم"), size=13, color="#DCFCE7"),
                ft.Text(ar(f"{total_amount:,.2f} جنيه"), size=30, weight=ft.FontWeight.BOLD, color="white"),
                ft.Text(ar(f"{today_label} • المبالغ المسجلة اليوم فقط"), size=11, color="#E2E8F0"),
            ], spacing=6), bgcolor="#15803D", padding=18, border_radius=17),
            ft.Row([
                daily_metric("عدد عمليات الدفع", payment_count, BLUE, ft.Icons.RECEIPT_LONG),
                daily_metric("عدد الطلاب", unique_students, PURPLE, ft.Icons.PEOPLE),
            ], spacing=8),
            ft.Row([
                ft.Text(ar("الطلاب الذين دفعوا اليوم"), size=16, weight=ft.FontWeight.BOLD,
                        color=TEXT_DARK, expand=True),
                ft.Text(ar(f"{len(payments)} عملية"), size=11, color=TEXT_MUTED),
            ]),
        ]
        if payment_cards:
            content_controls.extend(payment_cards)
        else:
            content_controls.append(ft.Container(
                content=ft.Column([
                    ft.Icon(ft.Icons.RECEIPT_LONG, size=45, color=TEXT_MUTED),
                    ft.Text(ar("لا توجد مدفوعات مسجلة اليوم"), color=TEXT_MUTED, size=13),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
                bgcolor=CARD_BG, padding=24, border_radius=14,
            ))

        page.views.append(ft.View(
            route="/daily-income", bgcolor=BG, padding=0,
            controls=[
                make_header("تحصيل اليوم", GREEN, back=lambda e: show_home(), actions=[
                    ft.IconButton(ft.Icons.REFRESH, icon_color="white",
                                  tooltip=ar("تحديث"), on_click=lambda e: show_daily_income())
                ]),
                ft.Container(content=ft.Column(content_controls, spacing=12,
                                               scroll=ft.ScrollMode.AUTO, expand=True),
                             padding=16, expand=True),
            ],
        ))
        page.update()

    # SCHEDULE - حصتان أسبوعيًا لكل صف في يومين ثابتين
    def show_schedule():
        page.views.clear()
        days = ["السبت", "الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة"]
        grades = sorted(set(db.get_all_years()))
        grade_field = ft.TextField(label=ar("اسم الصف / المجموعة"), hint_text=ar("مثال: الأول الإعدادي"), expand=True)
        if grades:
            grade_field.value = grades[0]
        day_one = ft.Dropdown(label=ar("اليوم الأول"), value=days[0], options=[ft.dropdown.Option(x) for x in days], expand=True)
        day_two = ft.Dropdown(label=ar("اليوم الثاني"), value=days[2], options=[ft.dropdown.Option(x) for x in days], expand=True)
        status = ft.Text("", size=12, color=RED)
        schedule_list = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

        def refresh_schedule():
            schedule_list.controls.clear()
            records = db.get_class_schedules()
            if not records:
                schedule_list.controls.append(ft.Container(content=ft.Text(ar("لم تتم إضافة مواعيد بعد"), color=TEXT_MUTED), bgcolor=CARD_BG, padding=18, border_radius=14))
            for item in records:
                schedule_list.controls.append(ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.EVENT_AVAILABLE, color=GREEN, size=25),
                        ft.Column([
                            ft.Text(ar(item["grade"]), weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                            ft.Text(ar(f'{item["day_one"]}  •  {item["day_two"]}'), color=TEXT_MUTED, size=12),
                            ft.Text(ar("حصتان أسبوعيًا"), color=GREEN, size=11),
                        ], expand=True, spacing=3),
                        ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=RED, tooltip=ar("حذف الموعد"), on_click=lambda e, g=item["grade"]: delete_schedule(g)),
                    ]), bgcolor=CARD_BG, padding=13, border_radius=14
                ))
            # تحديث الصفحة بعد تعديل عناصر القائمة؛ لا تستدعِ update على
            # عنصر فرعي قد لا يكون مرتبطًا بالصفحة بعد.
            page.update()

        def save_schedule(e):
            grade = (grade_field.value or "").strip()
            if not grade:
                status.value = ar("اكتب اسم الصف أولًا")
                page.update()
                return
            if day_one.value == day_two.value:
                status.value = ar("اختر يومين مختلفين")
                page.update()
                return
            try:
                db.save_class_schedule(grade, day_one.value, day_two.value)
                status.value = ar("تم حفظ يومي الحصص للصف بنجاح")
                status.color = GREEN
                refresh_schedule()
            except Exception as ex:
                status.value = ar(f"تعذر الحفظ: {ex}")
                status.color = RED
            page.update()

        def delete_schedule(grade):
            db.delete_class_schedule(grade)
            snack("تم حذف الموعد")
            refresh_schedule()

        page.views.append(ft.View(route="/schedule", bgcolor=BG, padding=0, controls=[
            make_header("جدول الحصص الأسبوعي", BLUE, back=lambda e: show_home()),
            ft.Container(content=ft.Column([
                ft.Container(content=ft.Column([
                    ft.Icon(ft.Icons.CALENDAR_MONTH, color="white", size=34),
                    ft.Text(ar("تنظيم مواعيد المجموعات"), color="white", size=18, weight=ft.FontWeight.BOLD),
                    ft.Text(ar("حدد يومين مختلفين لكل صف؛ وسيتم حفظ الجدول على الجهاز"), color="#E8F2FF", size=11),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=7), bgcolor=BLUE, padding=18, border_radius=18),
                ft.Container(content=ft.Column([
                    ft.Text(ar("إضافة أو تعديل موعد صف"), color=TEXT_DARK, weight=ft.FontWeight.BOLD),
                    grade_field, ft.Row([day_one, day_two], spacing=8),
                    ft.Text(ar("كل صف له حصتان أسبوعيًا في اليومين المحددين"), size=11, color=TEXT_MUTED),
                    status,
                    ft.Button(ar("حفظ الجدول"), icon=ft.Icons.SAVE, bgcolor=BLUE, color="white", height=48, on_click=save_schedule),
                ], spacing=10), bgcolor=CARD_BG, padding=15, border_radius=16),
                ft.Text(ar("المواعيد المسجلة"), size=16, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                schedule_list,
            ], spacing=13, scroll=ft.ScrollMode.AUTO, expand=True), padding=14, expand=True)
        ]))
        # أضف الـ View إلى الصفحة أولًا قبل تحديث أي عنصر داخله.
        page.update()
        refresh_schedule()

    # STUDENTS - عرض الطلاب مجمعين حسب الصف وحالة الدفع
    def show_students():
        page.views.clear()
        tm, ty = get_selected_period()
        all_students = db.get_all_students()
        paid_ids = db.get_paid_student_ids(tm, ty)
        grades = sorted({str(x.get("year", "")).strip() for x in all_students if x.get("year")})

        search = ft.TextField(
            hint_text=ar("ابحث بالاسم أو كود الطالب أو رقم الهاتف..."),
            prefix_icon=ft.Icons.SEARCH,
            suffix_icon=ft.Icons.CLEAR,
            on_change=lambda e: refresh_list(),
            border_color=PURPLE,
            expand=True,
        )
        grade_filter = ft.Dropdown(
            label=ar("تصفية حسب الصف"),
            value="الكل",
            options=[ft.dropdown.Option("الكل")] + [ft.dropdown.Option(g) for g in grades],
            on_select=lambda e: refresh_list(),
            expand=True,
        )
        payment_filter = ft.Dropdown(
            label=ar("عرض حالة الدفع"),
            value="الكل",
            options=[
                ft.dropdown.Option("الكل"),
                ft.dropdown.Option("دفعوا"),
                ft.dropdown.Option("لم يدفعوا"),
            ],
            on_select=lambda e: refresh_list(),
            expand=True,
        )

        result_count = ft.Text("", size=12, color=TEXT_MUTED)
        list_column = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

        def student_card(student, is_paid):
            return ft.Container(
                content=ft.Row([
                    ft.Container(
                        width=5, height=58,
                        bgcolor=GREEN if is_paid else RED,
                        border_radius=5,
                    ),
                    ft.Column([
                        ft.Text(
                            ar(student["name"]), size=14,
                            weight=ft.FontWeight.BOLD, color=TEXT_DARK,
                        ),
                        ft.Text(
                            ar(f'{student["code"]}  •  {student.get("phone") or "لا يوجد هاتف"}'),
                            size=10, color=TEXT_MUTED,
                        ),
                        ft.Text(
                            ar(f'{float(student.get("fee") or 0):g} جنيه شهريًا'),
                            size=10, color=TEXT_MUTED,
                        ),
                    ], spacing=3, expand=True),
                    ft.Column([
                        ft.Container(
                            content=ft.Text(
                                ar("دفع" if is_paid else "لم يدفع"),
                                size=10, color="white",
                                weight=ft.FontWeight.BOLD,
                            ),
                            bgcolor=GREEN if is_paid else RED,
                            padding=ft.Padding.symmetric(horizontal=9, vertical=5),
                            border_radius=20,
                        ),
                        ft.Button(
                            ar("التفاصيل"),
                            bgcolor=PURPLE,
                            color="white",
                            on_click=lambda e, sid=student["id"]: show_student_detail(sid),
                        ),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=5),
                ], spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor="#FFFFFF",
                padding=10,
                border_radius=13,
                shadow=ft.BoxShadow(
                    blur_radius=7,
                    color=ft.Colors.with_opacity(0.045, "#123B37"),
                    offset=ft.Offset(0, 2),
                ),
            )

        def group_label(title, count, color, icon):
            return ft.Container(
                content=ft.Row([
                    ft.Icon(icon, color=color, size=18),
                    ft.Text(ar(title), color=color, size=12, weight=ft.FontWeight.BOLD, expand=True),
                    ft.Container(
                        content=ft.Text(str(count), color=color, size=11, weight=ft.FontWeight.BOLD),
                        bgcolor=ft.Colors.with_opacity(0.10, color),
                        padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                        border_radius=20,
                    ),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.only(top=5, bottom=2),
            )

        def empty_group(message):
            return ft.Container(
                content=ft.Text(ar(message), color=TEXT_MUTED, size=11),
                bgcolor="#F7FAF9",
                padding=11,
                border_radius=10,
            )

        def refresh_list():
            query = (search.value or "").strip().casefold()
            selected_grade = grade_filter.value or "الكل"
            selected_payment = payment_filter.value or "الكل"

            filtered = []
            for student in all_students:
                searchable = " ".join(
                    str(student.get(k) or "")
                    for k in ("name", "code", "phone", "year")
                ).casefold()
                if query and query not in searchable:
                    continue
                if selected_grade != "الكل" and str(student.get("year")) != selected_grade:
                    continue
                filtered.append(student)

            result_count.value = ar(
                f"عدد النتائج: {len(filtered)} من أصل {len(all_students)} طالب"
            )
            list_column.controls.clear()

            if not filtered:
                list_column.controls.append(ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.PERSON_SEARCH, size=46, color=TEXT_MUTED),
                        ft.Text(ar("لا توجد نتائج مطابقة"), color=TEXT_MUTED, size=14),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
                    padding=28, bgcolor=CARD_BG, border_radius=15,
                ))
                page.update()
                return

            grouped = {}
            for student in filtered:
                grade = str(student.get("year") or "غير محدد").strip() or "غير محدد"
                grouped.setdefault(grade, {"paid": [], "unpaid": []})
                state = "paid" if student["id"] in paid_ids else "unpaid"
                grouped[grade][state].append(student)

            for grade in sorted(grouped, key=lambda value: value.casefold()):
                paid_students = sorted(
                    grouped[grade]["paid"], key=lambda item: str(item.get("name", "")).casefold()
                )
                unpaid_students = sorted(
                    grouped[grade]["unpaid"], key=lambda item: str(item.get("name", "")).casefold()
                )

                grade_controls = [
                    ft.Row([
                        ft.Column([
                            ft.Text(ar(grade), size=16, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                            ft.Text(ar(f"إجمالي الصف: {len(paid_students) + len(unpaid_students)} طالب"),
                                    size=10, color=TEXT_MUTED),
                        ], spacing=2, expand=True),
                        ft.Container(
                            content=ft.Text(ar(f"✓ {len(paid_students)} دفعوا"),
                                            color=GREEN, size=10, weight=ft.FontWeight.BOLD),
                            bgcolor="#EAF8F0", padding=8, border_radius=10,
                        ),
                        ft.Container(
                            content=ft.Text(ar(f"✕ {len(unpaid_students)} لم يدفعوا"),
                                            color=RED, size=10, weight=ft.FontWeight.BOLD),
                            bgcolor="#FFF0F0", padding=8, border_radius=10,
                        ),
                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=6),
                    ft.Divider(color="#E8EFED", height=1),
                ]

                if selected_payment in ("الكل", "دفعوا"):
                    grade_controls.append(group_label(
                        "الطلاب الذين دفعوا", len(paid_students), GREEN, ft.Icons.CHECK_CIRCLE
                    ))
                    if paid_students:
                        grade_controls.extend(student_card(student, True) for student in paid_students)
                    else:
                        grade_controls.append(empty_group("لا يوجد طلاب دفعوا في هذا الصف لهذا الشهر"))

                if selected_payment in ("الكل", "لم يدفعوا"):
                    grade_controls.append(group_label(
                        "الطلاب الذين لم يدفعوا", len(unpaid_students), RED, ft.Icons.CANCEL
                    ))
                    if unpaid_students:
                        grade_controls.extend(student_card(student, False) for student in unpaid_students)
                    else:
                        grade_controls.append(empty_group("كل طلاب هذا الصف دفعوا لهذا الشهر"))

                list_column.controls.append(ft.Container(
                    content=ft.Column(grade_controls, spacing=8),
                    bgcolor=CARD_BG,
                    padding=13,
                    border_radius=17,
                    shadow=ft.BoxShadow(
                        blur_radius=9,
                        color=ft.Colors.with_opacity(0.04, "#123B37"),
                        offset=ft.Offset(0, 2),
                    ),
                ))

            page.update()

        page.views.append(ft.View(
            route="/students", bgcolor=BG, padding=0,
            controls=[
                make_header("إدارة الطلاب", PURPLE, back=lambda e: show_home(), actions=[
                    ft.IconButton(
                        ft.Icons.TUNE, icon_color="white",
                        tooltip=ar("إعدادات الشهر"),
                        on_click=lambda e: show_settings(),
                    ),
                    ft.IconButton(
                        ft.Icons.PERSON_ADD, icon_color="white",
                        tooltip=ar("إضافة طالب"),
                        on_click=lambda e: show_add_student(),
                    ),
                ]),
                ft.Container(content=ft.Column([
                    ft.Row([search], spacing=8),
                    ft.Row([grade_filter, payment_filter], spacing=8),
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.CALENDAR_MONTH, color=BLUE, size=17),
                            ft.Text(
                                ar(f"حالة الدفع لشهر {MONTHS[tm-1]} {ty}"),
                                size=12, color=BLUE, weight=ft.FontWeight.BOLD,
                                expand=True,
                            ),
                        ]),
                        bgcolor="#EAF2FC", padding=10, border_radius=11,
                    ),
                    ft.Row([
                        ft.Container(
                            content=ft.Text(ar(f"إجمالي الطلاب: {len(all_students)}"),
                                            color=BLUE, weight=ft.FontWeight.BOLD, size=11),
                            bgcolor="#DBEAFE", padding=9, border_radius=9,
                        ),
                        ft.Container(
                            content=ft.Text(ar(f"دفعوا: {len(paid_ids)}"),
                                            color=GREEN, weight=ft.FontWeight.BOLD, size=11),
                            bgcolor="#D1FAE5", padding=9, border_radius=9,
                        ),
                        ft.Container(
                            content=ft.Text(ar(f"لم يدفعوا: {max(0, len(all_students)-len(paid_ids))}"),
                                            color=RED, weight=ft.FontWeight.BOLD, size=11),
                            bgcolor="#FEE2E2", padding=9, border_radius=9,
                        ),
                    ], wrap=True, spacing=7),
                    result_count,
                    list_column,
                    ft.Button(
                        ar("＋ إضافة طالب جديد"),
                        icon=ft.Icons.ADD,
                        bgcolor=PINK,
                        color="white",
                        on_click=lambda e: show_add_student(),
                        width=400,
                    ),
                ], spacing=10, expand=True, scroll=ft.ScrollMode.AUTO),
                    padding=12, expand=True,
                ),
            ],
        ))
        refresh_list()

    # ADD
    def show_add_student():
        page.views.clear()
        name, year = ft.TextField(label=ar("اسم الطالب"), width=500), ft.TextField(label=ar("الصف"), width=500)
        fee, phone = ft.TextField(label=ar("الرسوم"), value="120", width=500, keyboard_type=ft.KeyboardType.NUMBER), ft.TextField(label=ar("التليفون"), width=500)
        err = ft.Text("", color=RED, size=13)
        def save(e):
            if not (name.value or "").strip() or not (year.value or "").strip():
                err.value = ar("❌ اكتب الاسم والصف")
                page.update()
                return
            try: f = float(fee.value or 0)
            except: f = 0
            db.add_student(name.value.strip(), year.value.strip(), f, (phone.value or "").strip())
            snack("✅ تم الحفظ")
            show_students()
        page.views.append(ft.View(route="/add", bgcolor=BG, padding=0, controls=[make_header("إضافة طالب", PINK, back=lambda e: show_home()), ft.Container(content=ft.Column([name, year, fee, phone, err, ft.Container(height=10), ft.Row([ft.Button(ar("حفظ"), bgcolor=GREEN, expand=True, height=50, on_click=save, style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12))), ft.Button(ar("إلغاء"), bgcolor=TEXT_MUTED, expand=True, height=50, on_click=lambda e: show_home())], spacing=10)], spacing=10), padding=20, bgcolor=CARD_BG, border_radius=16, width=550)]))
        page.update()

    # EDIT STUDENT
    def show_edit_student(sid):
        page.views.clear()
        student = db.get_student_by_id(sid)
        if not student:
            show_students()
            return
        name = ft.TextField(label=ar("اسم الطالب"), value=student.get("name", ""), expand=True)
        year = ft.TextField(label=ar("الصف الدراسي"), value=student.get("year", ""), expand=True)
        fee = ft.TextField(label=ar("المصروف الشهري"), value=str(student.get("fee", 0)), keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        phone = ft.TextField(label=ar("رقم الهاتف"), value=student.get("phone", ""), keyboard_type=ft.KeyboardType.PHONE, expand=True)
        error = ft.Text("", color=RED, size=12)
        def save_edit(e):
            if not (name.value or "").strip() or not (year.value or "").strip():
                error.value = ar("الاسم والصف مطلوبان")
                page.update()
                return
            try:
                amount = float((fee.value or "0").replace(",", "."))
                if amount < 0: raise ValueError()
            except Exception:
                error.value = ar("اكتب قيمة رسوم صحيحة")
                page.update()
                return
            db.update_student(sid, name.value.strip(), year.value.strip(), amount, (phone.value or "").strip())
            snack("تم تحديث بيانات الطالب")
            show_student_detail(sid)
        page.views.append(ft.View(route="/edit", bgcolor=BG, padding=0, controls=[
            make_header("تعديل بيانات الطالب", PURPLE, back=lambda e: show_student_detail(sid)),
            ft.Container(content=ft.Column([
                ft.Text(ar(f'كود الطالب: {student["code"]}'), color=TEXT_MUTED, size=12),
                name, year, fee, phone, error,
                ft.Button(ar("حفظ التعديلات"), icon=ft.Icons.SAVE, bgcolor=GREEN, color="white", on_click=save_edit, width=400, height=48),
                ft.Button(ar("رجوع بدون حفظ"), on_click=lambda e: show_student_detail(sid), width=400),
            ], spacing=12), padding=18, bgcolor=CARD_BG, border_radius=14, expand=True)
        ]))
        page.update()

    # DETAIL
    def show_student_detail(sid, selected_year=None):
        page.views.clear()
        s = db.get_student_by_id(sid)
        if not s:
            show_students()
            return

        tm, current_year = get_selected_period()
        payment_year = int(selected_year) if selected_year is not None else current_year

        # السنوات السابقة القريبة + السنة الحالية + عشر سنوات قادمة،
        # مع إضافة أي سنوات موجودة بالفعل في سجل هذا الطالب.
        year_values = set(range(datetime.now().year - 5, datetime.now().year + 11))
        year_values.add(current_year)
        try:
            year_values.update(db.get_payment_years_for_student(sid))
        except Exception:
            pass
        year_options = sorted(year_values)

        payments = db.get_payments_for_student(sid, payment_year)
        paid_months = {p['month'] for p in payments}
        payload = json.dumps({"code": s['code'], "name": s['name'], "year": s['year'], "fee": s['fee']}, ensure_ascii=False)

        year_picker = ft.Dropdown(
            label=ar("سنة الدفع"),
            value=str(payment_year),
            options=[ft.dropdown.Option(str(y)) for y in year_options],
            on_select=lambda e: show_student_detail(sid, int(e.control.value)),
            width=220,
        )

        def toggle(m):
            def h(e):
                db.toggle_payment(sid, m, payment_year, s['fee'])
                show_student_detail(sid, payment_year)
            return h

        month_rows = []
        for start in range(1, 13, 4):
            row_items = []
            for m in range(start, min(start + 4, 13)):
                is_p = m in paid_months
                is_t = payment_year == current_year and m == tm
                col = GREEN if is_p else (AMBER if is_t else "#E2E8F0")
                status = "✓ دفع" if is_p else ("مطلوب" if is_t else "—")
                row_items.append(ft.Container(
                    content=ft.Text(ar(f"{MONTHS[m-1]}\n{status}"), size=11,
                                    color="white" if (is_p or is_t) else TEXT_DARK,
                                    text_align=ft.TextAlign.CENTER, weight=ft.FontWeight.BOLD),
                    bgcolor=col, padding=8, border_radius=8, expand=True,
                    on_click=toggle(m), ink=True, height=60,
                    alignment=ft.Alignment(0, 0)
                ))
            month_rows.append(ft.Row(row_items, spacing=6))

        def show_qr(e):
            def close(e2):
                dlg.open = False
                page.update()
            dlg = ft.AlertDialog(
                title=ft.Text(ar("كود QR"), color=PINK),
                content=ft.Column([ft.Text(ar(s['name']), size=16, weight=ft.FontWeight.BOLD),
                                   ft.Image(src=make_qr_data_url(payload), width=280, height=280)],
                                  horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                actions=[ft.TextButton(ar("إغلاق"), on_click=close)]
            )
            page.overlay.append(dlg)
            dlg.open = True
            page.update()

        page.views.append(ft.View(
            route="/detail", bgcolor=BG, padding=0,
            controls=[
                make_header(s['name'], PINK, back=lambda e: show_students(), actions=[
                    ft.IconButton(ft.Icons.EDIT, icon_color="white", tooltip=ar("تعديل البيانات"), on_click=lambda e: show_edit_student(sid)),
                    ft.IconButton(ft.Icons.QR_CODE, icon_color="white", tooltip=ar("عرض QR"), on_click=show_qr)
                ]),
                ft.Container(content=ft.Column([
                    ft.Container(content=ft.Column([
                        ft.Text(ar(f"الكود: {s['code']}"), size=12, color=TEXT_MUTED),
                        ft.Text(ar(f"الصف: {s['year']}"), size=14, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                        ft.Text(ar(f"الرسوم: {int(s['fee'])} ج/شهر"), size=14, color=PINK)
                    ], spacing=4), padding=14, bgcolor=CARD_BG, border_radius=12),
                    ft.Container(height=8),
                    ft.Row([ft.Text(ar("💰 سجل المدفوعات"), size=15, weight=ft.FontWeight.BOLD, color=PINK, expand=True), year_picker],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Text(ar(f"اختر السنة لتسجيل أو مراجعة مدفوعاتها — {payment_year}"), size=11, color=TEXT_MUTED),
                    *month_rows
                ], spacing=8, scroll=ft.ScrollMode.AUTO, expand=True), padding=16, expand=True)
            ]
        ))
        page.update()

    # SCANNER
    def show_scanner():
        page.views.clear()
        page.views.append(ft.View(route="/scan", bgcolor=BG, padding=0, controls=[make_header("مسح QR", GREEN, back=lambda e: show_home()), ft.Container(content=ft.Column([ft.Icon(ft.Icons.PHOTO_CAMERA_OUTLINED, size=100, color=TEXT_MUTED), ft.Container(height=16), ft.Text(ar("📷 ميزة الكاميرا قيد التطوير"), size=18, weight=ft.FontWeight.BOLD, color=TEXT_DARK), ft.Container(height=24), ft.Button(ar("رجوع"), bgcolor=GREEN, width=200, height=50, on_click=lambda e: show_home())], horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER, expand=True), padding=16, expand=True)]))
        page.update()

    # PRINTER - واجهة إنشاء PDF مطورة
    def show_printer():
        page.views.clear()
        years = db.get_all_years()
        grade_dd = ft.Dropdown(
            label=ar("اختر الصف"),
            options=[ft.dropdown.Option("كل الصفوف")] + [ft.dropdown.Option(y) for y in years],
            value="كل الصفوف", expand=True, border_color="#D8E5E2",
            focused_border_color=PINK, bgcolor="#FFFFFF",
        )
        status_dd = ft.Dropdown(
            label=ar("فلترة حالة الدفع"),
            options=[ft.dropdown.Option("الكل"), ft.dropdown.Option("المدفوعين فقط"), ft.dropdown.Option("غير المدفوعين فقط")],
            value="الكل", expand=True, border_color="#D8E5E2",
            focused_border_color=PINK, bgcolor="#FFFFFF",
        )
        cards = ft.TextField(
            label=ar("عدد الكروت في الصفحة"), value="9", width=170,
            keyboard_type=ft.KeyboardType.NUMBER, text_align=ft.TextAlign.CENTER,
            border_color="#D8E5E2", focused_border_color=PINK,
        )
        result = ft.Text("", size=12, color=TEXT_DARK, selectable=True)
        result_box = ft.Container(
            content=ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, color=TEXT_MUTED), result],
                           vertical_alignment=ft.CrossAxisAlignment.START, spacing=10),
            bgcolor="#F1F5F4", padding=14, border_radius=14,
            visible=False,
        )

        def update_preview(e=None):
            try:
                n = int(cards.value or 9)
                if n < 1 or n > 100:
                    preview.value = ar("اختر عددًا من 1 إلى 100 كارت")
                    preview.color = RED
                else:
                    preview.value = ar("كلما قل العدد كبر رمز QR وأصبح أوضح في الطباعة")
                    preview.color = TEXT_MUTED
            except Exception:
                preview.value = ar("اكتب عددًا صحيحًا من 1 إلى 100")
                preview.color = RED
            page.update()

        preview = ft.Text(ar("كلما قل العدد كبر رمز QR وأصبح أوضح في الطباعة"), size=11, color=TEXT_MUTED)
        cards.on_change = update_preview

        def section_label(number, title, subtitle):
            return ft.Row([
                ft.Container(content=ft.Text(str(number), color="white", weight=ft.FontWeight.BOLD, size=13),
                             width=28, height=28, alignment=ft.Alignment(0, 0),
                             bgcolor=PINK, border_radius=9),
                ft.Column([
                    ft.Text(ar(title), size=14, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                    ft.Text(ar(subtitle), size=10, color=TEXT_MUTED),
                ], spacing=2, expand=True),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def gen(e):
            students = db.get_all_students()
            if grade_dd.value != "كل الصفوف":
                students = [s for s in students if s['year'] == grade_dd.value]
            tm, ty = get_selected_period()
            paid = db.get_paid_student_ids(tm, ty)
            if status_dd.value == "المدفوعين فقط":
                students = [s for s in students if s['id'] in paid]
            elif status_dd.value == "غير المدفوعين فقط":
                students = [s for s in students if s['id'] not in paid]
            if not students:
                result.value = ar("لا يوجد طلاب مطابقون للاختيارات الحالية")
                result.color = RED
                result_box.bgcolor = "#FEF2F2"
                result_box.visible = True
                page.update()
                return
            try:
                pp = int(cards.value or 9)
                if pp < 1 or pp > 100:
                    raise ValueError
            except Exception:
                result.value = ar("من فضلك أدخل عددًا صحيحًا من 1 إلى 100")
                result.color = RED
                result_box.bgcolor = "#FEF2F2"
                result_box.visible = True
                page.update()
                return
            generate_button.disabled = True
            generate_button.text = ar("جارٍ إنشاء الملف...")
            page.update()
            success, path = generate_qr_pdf(students, pp, paid_ids=paid)
            generate_button.disabled = False
            generate_button.text = ar("إنشاء ملف PDF الآن")
            if success:
                result.value = ar(f"تم إنشاء الملف بنجاح\nعدد الطلاب: {len(students)}\nعدد الكروت في الصفحة: {pp}\nمكان الحفظ: {path}")
                result.color = GREEN
                result_box.bgcolor = "#ECFDF5"
            else:
                result.value = ar(f"تعذر إنشاء الملف: {path}")
                result.color = RED
                result_box.bgcolor = "#FEF2F2"
            result_box.visible = True
            page.update()

        def students_in_selected_grade():
            selected = grade_dd.value or "كل الصفوف"
            all_students = db.get_all_students()
            if selected == "كل الصفوف":
                return len(all_students)
            return sum(1 for student in all_students if str(student.get("year") or "") == str(selected))

        def update_grade_count(e=None):
            count = students_in_selected_grade()
            copies_info.value = ar(f"عدد طلاب الصف: {count} — سيتم ضبط عدد النسخ تلقائيًا على {count}")
            page.update()

        copies_info = ft.Text(ar(f"عدد طلاب الصف: {students_in_selected_grade()} — سيتم ضبط عدد النسخ تلقائيًا على {students_in_selected_grade()}"), size=12, color=BLUE, weight=ft.FontWeight.BOLD)
        grade_dd.on_change = update_grade_count

        async def open_native_print(e):
            selected_grade = grade_dd.value or "كل الفصول"
            if selected_grade == "كل الصفوف":
                selected_grade = "كل الفصول"
            default_copies = max(1, students_in_selected_grade())
            target_url = f"darsyprint://print?grade={quote(str(selected_grade), safe='')}&copies={default_copies}"
            try:
                await ft.UrlLauncher().launch_url(
                    target_url,
                    mode=ft.LaunchMode.EXTERNAL_APPLICATION,
                )
            except Exception as ex:
                result.value = ar(f"تعذر فتح مركز الطباعة: {ex}")
                result.color = RED
                result_box.bgcolor = "#FEF2F2"
                result_box.visible = True
                page.update()

        direct_print_button = ft.Button(
            content=ft.Row([
                ft.Icon(ft.Icons.PRINT, color="white"),
                ft.Text(ar("فتح مركز الطباعة المباشرة"), color="white", weight=ft.FontWeight.BOLD),
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=9),
            bgcolor=BLUE, color="white", height=54, expand=True,
            on_click=open_native_print,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14)),
        )
        native_print_card = ft.Container(
            content=ft.Column([
                section_label("3", "طباعة ملفات PDF والصور", "اطبع عدة ملفات مع معاينة الصفحات وإعدادات الطابعة الأصلية"),
                ft.Text(ar("سيُضاف اسم الفصل أسفل كل صفحة وعلامة «أبله ولاء جمعه» بشفافية خفيفة دون تغيير الملف الأصلي."), size=11, color=TEXT_MUTED),
                direct_print_button,
            ], spacing=12),
            bgcolor=CARD_BG, padding=16, border_radius=18,
        )

        generate_button = ft.Button(
            content=ft.Row([ft.Icon(ft.Icons.PICTURE_AS_PDF, color="white"),
                            ft.Text(ar("إنشاء ملف PDF الآن"), color="white", weight=ft.FontWeight.BOLD)],
                           alignment=ft.MainAxisAlignment.CENTER, spacing=9),
            bgcolor=PINK, color="white", height=54, expand=True, on_click=gen,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14)),
        )

        intro = ft.Container(
            content=ft.Row([
                ft.Container(content=ft.Icon(ft.Icons.PICTURE_AS_PDF, size=32, color="white"),
                             width=58, height=58, alignment=ft.Alignment(0, 0),
                             bgcolor=ft.Colors.with_opacity(0.18, "white"), border_radius=16),
                ft.Column([
                    ft.Text(ar("مركز إنشاء ملفات PDF"), size=18, weight=ft.FontWeight.BOLD, color="white"),
                    ft.Text(ar("جهّز كروت الطلاب ورموز QR للطباعة بسهولة"), size=11, color="#E5F4F1"),
                ], spacing=5, expand=True),
            ], spacing=13, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=18, bgcolor=PINK, border_radius=20,
        )
        filter_card = ft.Container(
            content=ft.Column([
                section_label("1", "تحديد الطلاب", "اختَر الصف وحالة الدفع المطلوبة"),
                grade_dd, copies_info, status_dd,
            ], spacing=13),
            bgcolor=CARD_BG, padding=16, border_radius=18,
        )
        layout_card = ft.Container(
            content=ft.Column([
                section_label("2", "تنسيق صفحة الطباعة", "حدد عدد الكروت التي تظهر في كل صفحة"),
                ft.Row([
                    ft.Column([cards, preview], spacing=5, expand=True),
                    ft.Container(content=ft.Column([
                        ft.Icon(ft.Icons.GRID_VIEW, color=PINK, size=25),
                        ft.Text(ar("شبكة الكروت"), size=10, color=TEXT_MUTED, weight=ft.FontWeight.BOLD),
                        ft.Text("A4", size=18, color=TEXT_DARK, weight=ft.FontWeight.BOLD),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                        padding=10, bgcolor="#F0F7F5", border_radius=13, width=100),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Row([
                    ft.Container(content=ft.Text(ar("4–6 كروت: QR كبير"), size=10, color=GREEN), bgcolor="#EAF8F0", padding=8, border_radius=9, expand=True),
                    ft.Container(content=ft.Text(ar("9–16: متوسط"), size=10, color=BLUE), bgcolor="#EEF5FC", padding=8, border_radius=9, expand=True),
                    ft.Container(content=ft.Text(ar("20–30: صغير"), size=10, color=AMBER), bgcolor="#FFF7E8", padding=8, border_radius=9, expand=True),
                ], spacing=6),
            ], spacing=13),
            bgcolor=CARD_BG, padding=16, border_radius=18,
        )
        page.views.append(ft.View(
            route="/printer", bgcolor=BG, padding=0,
            controls=[
                make_header("إنشاء وطباعة PDF", PINK, back=lambda e: show_home()),
                ft.Container(content=ft.Column([
                    intro, filter_card, layout_card, native_print_card, generate_button, result_box,
                    ft.Row([ft.Icon(ft.Icons.LIGHTBULB_OUTLINE, size=16, color=AMBER),
                            ft.Text(ar("سيتم حفظ الملف تلقائيًا في مجلد التنزيلات إذا كان متاحًا."), size=10, color=TEXT_MUTED)], spacing=7),
                ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True), padding=16, expand=True),
            ],
        ))
        page.update()

    # REPORTS - تقارير حسب الشهر والسنة المختارين من الإعدادات أو من هذه الصفحة
    def show_reports():
        page.views.clear()
        tm, ty = get_selected_period()
        year_values = set(range(datetime.now().year - 5, datetime.now().year + 11))
        year_values.update(db.get_payment_years())
        year_values.add(ty)
        month_picker = ft.Dropdown(
            label=ar("شهر التقرير"), value=str(tm),
            options=[ft.dropdown.Option(str(i), MONTHS[i-1]) for i in range(1, 13)],
            expand=True,
        )
        year_picker = ft.Dropdown(
            label=ar("سنة التقرير"), value=str(ty),
            options=[ft.dropdown.Option(str(y)) for y in sorted(year_values)],
            expand=True,
        )
        report_body = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)

        def metric_card(label, value, color, icon):
            return ft.Container(
                content=ft.Column([
                    ft.Icon(icon, color=color, size=22),
                    ft.Text(str(value), size=23, weight=ft.FontWeight.BOLD, color=color),
                    ft.Text(ar(label), size=11, color=TEXT_MUTED),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                bgcolor=CARD_BG, padding=12, border_radius=14, expand=True,
            )

        def refresh_report(e=None):
            try:
                month = int(month_picker.value)
                year = int(year_picker.value)
            except (TypeError, ValueError):
                snack("اختر الشهر والسنة أولًا", RED)
                return
            save_selected_period(month, year)
            students = db.get_all_students()
            paid_ids = db.get_paid_student_ids(month, year)
            paid_count = len(paid_ids)
            unpaid_count = max(0, len(students) - paid_count)
            percentage = round(paid_count / len(students) * 100) if students else 0
            annual = db.get_year_payment_summary(year)
            monthly_stats = db.get_monthly_payment_stats(year)
            month_data = next((x for x in monthly_stats if int(x['month']) == month), {"amount": 0, "payment_count": 0})
            # Expected monthly collection is the sum of each currently registered student's monthly fee.
            expected_amount = sum(float(student.get("fee", 0) or 0) for student in students)
            collected_amount = float(month_data.get("amount", 0) or 0)
            collection_ratio = min(collected_amount / expected_amount, 1.0) if expected_amount > 0 else 0
            remaining_amount = max(expected_amount - collected_amount, 0)
            over_collection = max(collected_amount - expected_amount, 0)
            report_body.controls.clear()
            report_body.controls.extend([
                ft.Container(content=ft.Text(ar(f"تقرير {MONTHS[month-1]} {year}"), size=17, weight=ft.FontWeight.BOLD, color=BLUE), bgcolor="#DBEAFE", padding=13, border_radius=12),
                ft.Row([
                    metric_card("إجمالي الطلاب", len(students), BLUE, ft.Icons.PEOPLE),
                    metric_card("دفعوا", paid_count, GREEN, ft.Icons.CHECK_CIRCLE),
                    metric_card("لم يدفعوا", unpaid_count, RED, ft.Icons.ASSESSMENT),
                ], spacing=7),
                ft.Container(content=ft.Column([
                    ft.Row([ft.Text(ar("نسبة التحصيل للشهر المختار"), weight=ft.FontWeight.BOLD, color=TEXT_DARK), ft.Text(f"{percentage}%", color=GREEN, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=percentage / 100 if students else 0, color=GREEN, bgcolor="#FEE2E2", bar_height=13),
                    ft.Text(ar(f"عدد عمليات الدفع: {month_data.get('payment_count', 0)} • إجمالي المحصل: {float(month_data.get('amount', 0) or 0):,.0f} جنيه"), size=11, color=TEXT_MUTED),
                ], spacing=9), bgcolor=CARD_BG, padding=14, border_radius=14),
                ft.Container(content=ft.Column([
                    ft.Text(ar("مقارنة التحصيل الشهري"), size=15, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                    ft.Row([
                        ft.Container(content=ft.Column([
                            ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, color=BLUE, size=23),
                            ft.Text(ar(f"{expected_amount:,.2f} جنيه"), size=17, weight=ft.FontWeight.BOLD, color=BLUE),
                            ft.Text(ar("المبلغ المراد تحصيله"), size=11, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=5),
                        bgcolor="#EFF6FF", padding=12, border_radius=12, expand=True),
                        ft.Container(content=ft.Column([
                            ft.Icon(ft.Icons.PAYMENTS, color=GREEN, size=23),
                            ft.Text(ar(f"{collected_amount:,.2f} جنيه"), size=17, weight=ft.FontWeight.BOLD, color=GREEN),
                            ft.Text(ar("المبلغ الذي تم تحصيله"), size=11, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=5),
                        bgcolor="#ECFDF5", padding=12, border_radius=12, expand=True),
                    ], spacing=8),
                    ft.Row([
                        ft.Text(ar("نسبة تحصيل المبلغ المستهدف"), size=11, color=TEXT_MUTED),
                        ft.Text(ar(f"{(collected_amount / expected_amount * 100) if expected_amount > 0 else 0:.1f}%"), size=12, weight=ft.FontWeight.BOLD, color=GREEN),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=collection_ratio, color=GREEN, bgcolor="#DBEAFE", bar_height=12),
                    ft.Text(
                        ar((f"المتبقي للتحصيل: {remaining_amount:,.2f} جنيه" if remaining_amount > 0 else
                            f"تم تحصيل المستهدف بالكامل، وزيادة {over_collection:,.2f} جنيه" if over_collection > 0 else
                            "تم تحصيل المبلغ المستهدف بالكامل")),
                        size=12, weight=ft.FontWeight.BOLD,
                        color=AMBER if remaining_amount > 0 else GREEN,
                    ),
                ], spacing=10), bgcolor=CARD_BG, padding=14, border_radius=14),
            ])

            # Breakdown by grade for the selected month
            grade_map = {}
            for student in students:
                grade_map.setdefault(str(student.get('year') or 'غير محدد'), []).append(student)
            grade_cards = []
            for grade, group in sorted(grade_map.items(), key=lambda item: item[0]):
                paid_in_grade = sum(1 for student in group if student['id'] in paid_ids)
                unpaid_in_grade = len(group) - paid_in_grade
                ratio = paid_in_grade / len(group) if group else 0
                grade_cards.append(ft.Container(content=ft.Column([
                    ft.Row([
                        ft.Text(ar(grade), size=13, weight=ft.FontWeight.BOLD, color=TEXT_DARK, expand=True),
                        ft.Text(ar(f"{len(group)} طالب"), size=11, color=BLUE),
                    ]),
                    ft.Row([
                        ft.Text(ar(f"دفعوا: {paid_in_grade}"), size=11, color=GREEN),
                        ft.Text(ar(f"لم يدفعوا: {unpaid_in_grade}"), size=11, color=RED),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=ratio, color=GREEN, bgcolor="#FEE2E2", bar_height=9),
                ], spacing=6), bgcolor=CARD_BG, padding=12, border_radius=12))
            report_body.controls.append(ft.Text(ar("تفصيل التحصيل حسب الصف"), size=15, weight=ft.FontWeight.BOLD, color=TEXT_DARK))
            report_body.controls.extend(grade_cards or [ft.Text(ar("لا توجد بيانات طلاب"), color=TEXT_MUTED)])

            # Annual revenue chart-like bars for all months
            max_amount = max([float(x.get('amount', 0) or 0) for x in monthly_stats] or [0])
            monthly_rows = []
            for item in monthly_stats:
                amount = float(item.get('amount', 0) or 0)
                monthly_rows.append(ft.Row([
                    ft.Container(width=66, content=ft.Text(ar(MONTHS[int(item['month'])-1]), size=10, color=TEXT_MUTED)),
                    ft.ProgressBar(value=(amount / max_amount) if max_amount else 0, color=BLUE if int(item['month']) == month else PURPLE, bgcolor="#EDE9FE", bar_height=10, expand=True),
                    ft.Container(width=78, content=ft.Text(ar(f"{amount:,.0f} ج"), size=10, color=TEXT_DARK, text_align=ft.TextAlign.END)),
                ], spacing=6))
            report_body.controls.append(ft.Row([
                metric_card("إيرادات السنة", f"{float(annual.get('revenue', 0) or 0):,.0f} ج", GREEN, ft.Icons.ACCOUNT_BALANCE_WALLET),
                metric_card("عمليات الدفع", annual.get("payment_count", 0), BLUE, ft.Icons.RECEIPT_LONG),
                metric_card("طلاب دفعوا خلال السنة", annual.get("unique_students", 0), PURPLE, ft.Icons.GROUP),
            ], spacing=7))
            report_body.controls.append(ft.Container(content=ft.Column([
                ft.Text(ar(f"الإيرادات الشهرية لعام {year}"), size=14, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                *monthly_rows,
                ft.Divider(),
                ft.Text(ar(f"إجمالي إيرادات السنة: {float(annual.get('revenue', 0) or 0):,.0f} جنيه"), size=12, weight=ft.FontWeight.BOLD, color=GREEN),
            ], spacing=9), bgcolor=CARD_BG, padding=14, border_radius=14))
            # report_body أصبح جزءًا من الـ View؛ حدّث الصفحة من المستوى الأعلى.
            page.update()

        month_picker.on_select = refresh_report
        year_picker.on_select = refresh_report
        page.views.append(ft.View(
            route="/reports", bgcolor=BG, padding=0,
            controls=[
                make_header("التقارير والتحليلات", BLUE, back=lambda e: show_home(), actions=[
                    ft.IconButton(ft.Icons.TUNE, icon_color="white", tooltip=ar("الإعدادات"), on_click=lambda e: show_settings())
                ]),
                ft.Container(content=ft.Column([
                    ft.Text(ar("حدد الشهر والسنة لعرض تقريرهما وتحديث الفترة المعتمدة في التطبيق"), size=12, color=TEXT_MUTED),
                    ft.Row([month_picker, year_picker], spacing=8),
                    report_body,
                ], spacing=10, expand=True), padding=14, expand=True),
            ],
        ))
        # يجب ربط عناصر التقرير بالصفحة قبل بناء محتواها وتحديثها.
        page.update()
        refresh_report()


    show_login()

if __name__ == "__main__":
    ft.run(main)
