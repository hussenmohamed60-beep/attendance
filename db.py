"""
db.py — SQLite persistence layer for the attendance app.

Two tables:
  - sections: one row per class section (name + unique short code)
  - attendance: one row per student check-in (section, student id, date, time)

A UNIQUE constraint on (section_id, student_id, attendance_date) stops the
same student from checking in twice for the same section on the same day.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

# Keep the DB file next to this script, regardless of the working directory
# Streamlit happens to be launched from.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendance.db")


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                section_id INTEGER NOT NULL,
                section_name TEXT NOT NULL,
                student_id TEXT NOT NULL,
                attendance_date TEXT NOT NULL,
                attendance_time TEXT NOT NULL,
                UNIQUE(section_id, student_id, attendance_date),
                FOREIGN KEY (section_id) REFERENCES sections (id)
            )
            """
        )
        conn.commit()


def add_section(name: str, code: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO sections (name, code, created_at) VALUES (?, ?, ?)",
            (name, code, datetime.now().isoformat()),
        )
        conn.commit()


def get_sections() -> list:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM sections ORDER BY name").fetchall()
        return [dict(row) for row in rows]


def get_section_by_code(code: str) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM sections WHERE code = ?", (code,)).fetchone()
        return dict(row) if row else None


def delete_section(section_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM sections WHERE id = ?", (section_id,))
        conn.execute("DELETE FROM attendance WHERE section_id = ?", (section_id,))
        conn.commit()


def record_attendance(section_id: int, section_name: str, student_id: str):
    """Insert one attendance row. Returns (success: bool, message: str)."""
    now = datetime.now()
    with get_connection() as conn:
        try:
            conn.execute(
                """INSERT INTO attendance
                   (section_id, section_name, student_id, attendance_date, attendance_time)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    section_id,
                    section_name,
                    student_id,
                    now.strftime("%Y-%m-%d"),
                    now.strftime("%H:%M:%S"),
                ),
            )
            conn.commit()
            return True, "Attendance recorded successfully!"
        except sqlite3.IntegrityError:
            return False, "You've already checked in for this section today."


def get_attendance(section_id: Optional[int] = None) -> list:
    with get_connection() as conn:
        if section_id:
            rows = conn.execute(
                "SELECT * FROM attendance WHERE section_id = ? "
                "ORDER BY attendance_date DESC, attendance_time DESC",
                (section_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM attendance ORDER BY attendance_date DESC, attendance_time DESC"
            ).fetchall()
        return [dict(row) for row in rows]
