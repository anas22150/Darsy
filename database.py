# database.py
import sqlite3
import shutil
import os
from datetime import datetime

class DatabaseManager:
    def __init__(self, db_name='scanner.db'):
        self.db_name = db_name
        self.conn = sqlite3.connect(db_name)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE,
                name TEXT NOT NULL,
                year TEXT NOT NULL,
                fee REAL DEFAULT 0,
                phone TEXT,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                month INTEGER NOT NULL,
                year_num INTEGER NOT NULL,
                paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, month, year_num)
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS class_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                grade TEXT NOT NULL UNIQUE,
                day_one TEXT NOT NULL,
                day_two TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        self.conn.commit()

    def get_setting(self, key, default=None):
        self.cursor.execute('SELECT setting_value FROM app_settings WHERE setting_key=?', (str(key),))
        row = self.cursor.fetchone()
        return row['setting_value'] if row else default

    def set_setting(self, key, value):
        self.cursor.execute(
            'INSERT INTO app_settings (setting_key, setting_value) VALUES (?, ?) '
            'ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value',
            (str(key), str(value))
        )
        self.conn.commit()

    def export_db(self, target_path):
        try:
            self.conn.commit()
            shutil.copy2(self.db_name, target_path)
            return True, target_path
        except Exception as e:
            return False, str(e)

    def import_db(self, source_path):
        try:
            src = sqlite3.connect(source_path)
            src.row_factory = sqlite3.Row
            sc = src.cursor()
            n_students, n_payments, errors = 0, 0, []
            id_map = {}
            try:
                sc.execute("SELECT id, code, name, year, fee, phone FROM students")
                for row in sc.fetchall():
                    try:
                        old_id = row['id']
                        code = row['code']
                        existing = self.get_student_by_code(code)
                        if existing:
                            id_map[old_id] = existing['id']
                            continue
                        self.cursor.execute(
                            'INSERT INTO students (code, name, year, fee, phone) VALUES (?,?,?,?,?)',
                            (code, row['name'], row['year'], row['fee'] or 0, row['phone'] or '')
                        )
                        id_map[old_id] = self.cursor.lastrowid
                        n_students += 1
                    except Exception as e:
                        errors.append(f"طالب: {e}")
            except Exception as e:
                errors.append(f"قراءة الطلاب: {e}")
            try:
                sc.execute("SELECT student_id, amount, month, year_num FROM payments")
                for row in sc.fetchall():
                    try:
                        new_sid = id_map.get(row['student_id'])
                        if not new_sid: continue
                        existing = self.cursor.execute(
                            'SELECT id FROM payments WHERE student_id=? AND month=? AND year_num=?',
                            (new_sid, row['month'], row['year_num'])
                        ).fetchone()
                        if existing: continue
                        self.cursor.execute(
                            'INSERT INTO payments (student_id, amount, month, year_num) VALUES (?,?,?,?)',
                            (new_sid, row['amount'], row['month'], row['year_num'])
                        )
                        n_payments += 1
                    except Exception as e:
                        errors.append(f"دفعة: {e}")
            except Exception as e:
                errors.append(f"قراءة المدفوعات: {e}")
            self.conn.commit()
            src.close()
            return True, f"تم استيراد {n_students} طالب و {n_payments} دفعة", errors
        except Exception as e:
            return False, f"خطأ: {e}", []

    def add_student(self, name, year, fee, phone):
        code = f"STU-{int(datetime.now().timestamp() * 1000) % 1000000:06d}"
        self.cursor.execute(
            'INSERT INTO students (code, name, year, fee, phone) VALUES (?, ?, ?, ?, ?)',
            (code, name, year, fee, phone)
        )
        self.conn.commit()
        return code

    def get_all_students(self):
        self.cursor.execute('SELECT * FROM students ORDER BY year, name')
        return [dict(row) for row in self.cursor.fetchall()]

    def get_student_by_code(self, code):
        self.cursor.execute('SELECT * FROM students WHERE code = ?', (code,))
        row = self.cursor.fetchone()
        return dict(row) if row else None

    def get_student_by_id(self, student_id):
        self.cursor.execute('SELECT * FROM students WHERE id = ?', (student_id,))
        row = self.cursor.fetchone()
        return dict(row) if row else None

    def update_student(self, student_id, name, year, fee, phone):
        self.cursor.execute(
            'UPDATE students SET name=?, year=?, fee=?, phone=? WHERE id=?',
            (name, year, fee, phone, student_id)
        )
        self.conn.commit()

    def delete_student(self, student_id):
        self.cursor.execute('DELETE FROM payments WHERE student_id = ?', (student_id,))
        self.cursor.execute('DELETE FROM students WHERE id = ?', (student_id,))
        self.conn.commit()

    def get_payments_for_student(self, student_id, year_num):
        self.cursor.execute(
            'SELECT * FROM payments WHERE student_id = ? AND year_num = ?',
            (student_id, year_num)
        )
        return [dict(row) for row in self.cursor.fetchall()]

    def get_payment_years_for_student(self, student_id):
        self.cursor.execute(
            'SELECT DISTINCT year_num FROM payments WHERE student_id = ? ORDER BY year_num',
            (student_id,)
        )
        return [int(row['year_num']) for row in self.cursor.fetchall()]

    def toggle_payment(self, student_id, month, year_num, amount):
        self.cursor.execute(
            'SELECT id FROM payments WHERE student_id=? AND month=? AND year_num=?',
            (student_id, month, year_num)
        )
        existing = self.cursor.fetchone()
        if existing:
            self.cursor.execute('DELETE FROM payments WHERE id=?', (existing['id'],))
            self.conn.commit()
            return False
        else:
            self.cursor.execute(
                'INSERT INTO payments (student_id, amount, month, year_num) VALUES (?, ?, ?, ?)',
                (student_id, amount, month, year_num)
            )
            self.conn.commit()
            return True

    def get_today_payments(self):
        """Return today's payments using the device's local timezone."""
        self.cursor.execute('''
            SELECT p.id, p.student_id, p.amount, p.month, p.year_num,
                   p.paid_at, s.name, s.year AS grade, s.code
            FROM payments p
            JOIN students s ON s.id = p.student_id
            WHERE date(p.paid_at, 'localtime') = date('now', 'localtime')
            ORDER BY p.paid_at DESC, p.id DESC
        ''')
        return [dict(row) for row in self.cursor.fetchall()]

    def get_today_revenue(self):
        self.cursor.execute('''
            SELECT COUNT(*) AS payment_count,
                   COALESCE(SUM(amount), 0) AS revenue,
                   COUNT(DISTINCT student_id) AS unique_students
            FROM payments
            WHERE date(paid_at, 'localtime') = date('now', 'localtime')
        ''')
        row = self.cursor.fetchone()
        return dict(row) if row else {"payment_count": 0, "revenue": 0, "unique_students": 0}

    def get_paid_student_ids(self, month, year_num):
        self.cursor.execute(
            'SELECT student_id FROM payments WHERE month=? AND year_num=?',
            (month, year_num)
        )
        return {row['student_id'] for row in self.cursor.fetchall()}

    def get_payment_years(self):
        self.cursor.execute('SELECT DISTINCT year_num FROM payments ORDER BY year_num')
        return [int(row['year_num']) for row in self.cursor.fetchall()]

    def get_year_payment_summary(self, year_num):
        self.cursor.execute('''
            SELECT COUNT(*) AS payment_count,
                   COALESCE(SUM(amount), 0) AS revenue,
                   COUNT(DISTINCT student_id) AS unique_students
            FROM payments WHERE year_num=?
        ''', (int(year_num),))
        row = self.cursor.fetchone()
        return dict(row) if row else {"payment_count": 0, "revenue": 0, "unique_students": 0}

    def get_monthly_payment_stats(self, year_num):
        self.cursor.execute('''
            SELECT month, COUNT(*) AS payment_count, COALESCE(SUM(amount), 0) AS amount
            FROM payments WHERE year_num=? GROUP BY month ORDER BY month
        ''', (int(year_num),))
        rows = {int(row['month']): dict(row) for row in self.cursor.fetchall()}
        return [
            {"month": month, "payment_count": int(rows.get(month, {}).get("payment_count", 0)),
             "amount": float(rows.get(month, {}).get("amount", 0) or 0)}
            for month in range(1, 13)
        ]

    def get_grade_payment_summary(self, year_num):
        self.cursor.execute('''
            SELECT s.year AS grade, COUNT(p.id) AS payment_count,
                   COALESCE(SUM(p.amount), 0) AS amount
            FROM payments p JOIN students s ON s.id=p.student_id
            WHERE p.year_num=? GROUP BY s.year ORDER BY s.year
        ''', (int(year_num),))
        return [dict(row) for row in self.cursor.fetchall()]

    def get_all_years(self):
        self.cursor.execute('SELECT DISTINCT year FROM students ORDER BY year')
        return [row['year'] for row in self.cursor.fetchall()]

    def save_class_schedule(self, grade, day_one, day_two):
        grade = str(grade).strip()
        day_one, day_two = str(day_one).strip(), str(day_two).strip()
        if not grade or not day_one or not day_two or day_one == day_two:
            raise ValueError('يجب اختيار صف ويومين مختلفين')
        self.cursor.execute('''
            SELECT grade, day_one, day_two FROM class_schedule
            WHERE grade <> ? AND (day_one IN (?, ?) OR day_two IN (?, ?))
        ''', (grade, day_one, day_two, day_one, day_two))
        conflicts = self.cursor.fetchall()
        if conflicts:
            occupied = sorted({d for row in conflicts for d in (row['day_one'], row['day_two']) if d in (day_one, day_two)})
            raise ValueError('يوجد صف آخر له حصة في: ' + '، '.join(occupied))
        self.cursor.execute('''
            INSERT INTO class_schedule (grade, day_one, day_two, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(grade) DO UPDATE SET
                day_one=excluded.day_one,
                day_two=excluded.day_two,
                updated_at=CURRENT_TIMESTAMP
        ''', (grade, day_one, day_two))
        self.conn.commit()

    def delete_class_schedule(self, grade):
        self.cursor.execute('DELETE FROM class_schedule WHERE grade=?', (str(grade),))
        self.conn.commit()

    def get_class_schedules(self):
        self.cursor.execute('SELECT * FROM class_schedule ORDER BY grade COLLATE NOCASE')
        return [dict(row) for row in self.cursor.fetchall()]
