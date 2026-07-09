"""
app.py — Barcode Attendance System

One QR/barcode is generated per section. Every student in that section
scans the same code, then types in their own Student ID to check in.
Teachers can review live attendance and export it to Excel at any time.

Run with:  streamlit run app.py
"""

from datetime import datetime
from io import BytesIO

import pandas as pd
import streamlit as st

from barcode_utils import (
    decode_qr_from_uploaded_image,
    generate_qr_image_bytes,
    make_section_payload,
    parse_section_payload,
    slugify_code,
)
from db import (
    add_section,
    delete_section,
    get_attendance,
    get_section_by_code,
    get_sections,
    init_db,
    record_attendance,
)

st.set_page_config(page_title="Barcode Attendance System", page_icon="🗓️", layout="wide")
init_db()

# 🔒 Change this before sharing the app link with students — it's the only
# thing gating access to the Teacher Dashboard (section management + records).
TEACHER_PASSWORD = "changeme123"

# 🌐 The address where THIS app is actually reachable from student phones.
# The barcode encodes a link built from this, so it must be an address their
# phones can actually open — not "localhost" (that only means "this computer").
#   - Same Wi-Fi network: use your computer's local network IP, e.g.
#     "http://192.168.1.23:8501". Find it with `ipconfig` (Windows, look for
#     "IPv4 Address" under your Wi-Fi adapter) or `ifconfig`/`ip a` (Mac/Linux).
#   - Deployed publicly (Streamlit Community Cloud, your own server, etc.):
#     use that public https:// URL instead.
BASE_URL = "https://hussen-attendance.streamlit.app"  # <-- CHANGE THIS


# ============================================================= Home =====
def render_home():
    st.title("🗓️ Barcode Attendance System")
    st.markdown(
        """
Welcome! This app runs classroom attendance with a scan-and-check-in flow.

**How it works**
1. A teacher creates a *Section* and generates one barcode for it.
2. That barcode is shown to the whole class (projector, printout, or shared
   screen) — every student in the section scans the *same* code.
3. Each student scans it with their own device's camera (or types the code
   manually) and then enters their Student ID.
4. The teacher can view live attendance and export it to Excel anytime.

Use the sidebar to switch between **Teacher Dashboard** and **Student Check-In**.
        """
    )
    st.info(
        "Camera scanning needs a webcam-enabled browser, and HTTPS if the app "
        "isn't running on localhost. There's always a manual code-entry "
        "fallback on the Check-In page if a camera isn't available."
    )


# =================================================== Teacher Dashboard ===
def render_teacher_dashboard():
    st.title("👨‍🏫 Teacher Dashboard")

    # No st.rerun() here on purpose: setting the session flag and letting the
    # rest of the function fall through in the same run means a correct
    # password shows the dashboard immediately, in one pass.
    if not st.session_state.get("teacher_authed"):
        st.subheader("🔒 Teacher Login")
        pw = st.text_input("Teacher password", type="password")
        if st.button("Log in"):
            if pw == TEACHER_PASSWORD:
                st.session_state.teacher_authed = True
            else:
                st.error("Incorrect password.")

    if not st.session_state.get("teacher_authed"):
        st.stop()

    tab_manage, tab_barcode, tab_records = st.tabs(
        ["📚 Manage Sections", "🔳 Generate Barcode", "📊 Attendance Records"]
    )

    # ---- Manage Sections ----
    with tab_manage:
        st.subheader("Add a New Section")
        with st.form("add_section_form", clear_on_submit=True):
            name = st.text_input("Section name", placeholder="e.g., CCNA - Section A")
            custom_code = st.text_input(
                "Custom code (optional)", placeholder="Auto-generated if left blank"
            )
            submitted = st.form_submit_button("Add Section")
            if submitted:
                if not name.strip():
                    st.error("Please enter a section name.")
                else:
                    code = (
                        custom_code.strip().upper()
                        if custom_code.strip()
                        else slugify_code(name)
                    )
                    existing_codes = {s["code"] for s in get_sections()}
                    original_code, suffix = code, 1
                    while code in existing_codes:
                        code = f"{original_code}-{suffix}"
                        suffix += 1
                    try:
                        add_section(name.strip(), code)
                        st.success(f"Section '{name}' added with code `{code}`.")
                    except Exception as e:
                        st.error(f"Could not add section: {e}")

        st.divider()
        st.subheader("Existing Sections")
        sections = get_sections()
        if not sections:
            st.info("No sections yet. Add one above to get started.")
        else:
            for s in sections:
                col1, col2, col3 = st.columns([3, 2, 1])
                col1.write(f"**{s['name']}**")
                col2.code(s["code"])
                if col3.button("🗑️ Delete", key=f"del_{s['id']}"):
                    delete_section(s["id"])
                    st.rerun()

    # ---- Generate Barcode ----
    with tab_barcode:
        sections = get_sections()
        if not sections:
            st.warning("Create a section first in the 'Manage Sections' tab.")
        else:
            section_names = {s["name"]: s for s in sections}
            chosen = st.selectbox("Choose a section", list(section_names.keys()))
            section = section_names[chosen]
            payload = make_section_payload(BASE_URL, section["code"])
            qr_bytes = generate_qr_image_bytes(payload)

            st.image(qr_bytes, caption=f"{section['name']}  (code: {section['code']})", width=320)
            st.download_button(
                "⬇️ Download Barcode (PNG)",
                data=qr_bytes,
                file_name=f"barcode_{section['code']}.png",
                mime="image/png",
            )
            st.caption(
                "Display this on a projector, print it, or share the image — "
                "every student in this section scans the same barcode. "
                "Scanning it with a phone's normal camera app opens this link directly:"
            )
            st.code(payload, language=None)

    # ---- Attendance Records ----
    with tab_records:
        sections = get_sections()
        section_filter = st.selectbox(
            "Filter by section", ["All sections"] + [s["name"] for s in sections]
        )
        section_id = None
        if section_filter != "All sections":
            section_id = next(s["id"] for s in sections if s["name"] == section_filter)

        records = get_attendance(section_id)
        if not records:
            st.info("No attendance records yet.")
        else:
            df = pd.DataFrame(records)[
                ["section_name", "student_id", "attendance_date", "attendance_time"]
            ]
            df.columns = ["Section", "Student ID", "Date", "Time"]
            st.dataframe(df, width="stretch", hide_index=True)

            output = BytesIO()
            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                df.to_excel(writer, sheet_name="Attendance Log", index=False)
                pivot = (
                    df.pivot_table(
                        index="Student ID",
                        columns="Date",
                        values="Time",
                        aggfunc=lambda x: "Present",
                    )
                    .fillna("Absent")
                )
                pivot.to_excel(writer, sheet_name="Summary")

            st.download_button(
                "⬇️ Download Attendance (Excel)",
                data=output.getvalue(),
                file_name=f"attendance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )


# =================================================== Student Check-In ===
def render_student_checkin():
    st.title("🎓 Student Check-In")

    if "checked_section" not in st.session_state:
        st.session_state.checked_section = None

    # --- Step 1: identify the section, via camera or manual code ---
    if st.session_state.checked_section is None:
        st.markdown("**Step 1 — Scan the section barcode**")
        img = st.camera_input("Point your camera at the barcode")

        if img is not None:
            decoded = decode_qr_from_uploaded_image(img)
            code = parse_section_payload(decoded) if decoded else None
            if code:
                section = get_section_by_code(code)
                if section:
                    st.session_state.checked_section = section
                else:
                    st.error("This barcode doesn't match any known section.")
            else:
                st.error(
                    "Couldn't read a barcode from that photo. Try again, hold "
                    "steadier, or enter the code manually below."
                )

        if st.session_state.checked_section is None:
            with st.expander("Or enter the section code manually"):
                manual_code = st.text_input("Section code")
                if st.button("Confirm code"):
                    section = get_section_by_code(manual_code.strip().upper())
                    if section:
                        st.session_state.checked_section = section
                    else:
                        st.error("No section found with that code.")

    # --- Step 2: student ID entry (falls through in the same run once a
    # section is identified above, so there's no round-trip delay) ---
    section = st.session_state.checked_section
    if section is not None:
        st.success(f"Section identified: **{section['name']}**")
        if st.button("🔄 Scan a different section"):
            st.session_state.checked_section = None
            st.rerun()
        else:
            st.markdown("**Step 2 — Enter your Student ID**")
            with st.form("checkin_form", clear_on_submit=True):
                student_id = st.text_input("Student ID")
                submitted = st.form_submit_button("Check In")
                if submitted:
                    if not student_id.strip():
                        st.error("Please enter your Student ID.")
                    else:
                        ok, message = record_attendance(
                            section["id"], section["name"], student_id.strip()
                        )
                        if ok:
                            st.success(message)
                            st.balloons()
                        else:
                            st.warning(message)


# ========================================================= Router =======
PAGES = {
    "🏠 Home": render_home,
    "👨‍🏫 Teacher Dashboard": render_teacher_dashboard,
    "🎓 Student Check-In": render_student_checkin,
}

# If a student arrives via a scanned link (?section=CODE), skip straight to
# Student Check-In with that section already identified. Only applied once
# per session so a later "Scan a different section" click isn't immediately
# overridden again by the same URL on the next rerun.
qp_section_code = st.query_params.get("section")
if qp_section_code and not st.session_state.get("qp_applied"):
    st.session_state.qp_applied = True
    matched = get_section_by_code(qp_section_code.strip().upper())
    if matched:
        st.session_state.checked_section = matched

page_names = list(PAGES.keys())
default_index = page_names.index("🎓 Student Check-In") if qp_section_code else 0

st.sidebar.title("Navigation")
choice = st.sidebar.radio("Go to", page_names, index=default_index)
PAGES[choice]()
