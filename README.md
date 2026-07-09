# Barcode Attendance System

A Streamlit app for classroom attendance: generate one QR/barcode per
section, students scan it (or type the code) then enter their Student ID,
and the teacher can export everything to Excel.

## Files

- `app.py` — the whole application (Home / Teacher Dashboard / Student Check-In)
- `db.py` — SQLite persistence (sections + attendance records)
- `barcode_utils.py` — generates and decodes the QR code
- `requirements.txt` — dependencies

All four files must sit in the **same folder**.

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open the URL Streamlit prints (usually `http://localhost:8501`).

## How it works

1. **Teacher Dashboard** (password-protected, see below) → *Manage Sections*:
   create a section (e.g. "CCNA - Section A"); a short code is generated
   automatically, or you can set your own.
2. *Generate Barcode* tab: pick the section, a QR code appears — download it
   or display it straight from the app on a projector/screen. It's the same
   image for the whole section, every time. The QR encodes a real link
   (`http://.../?section=CODE`), not just plain text.
3. A student points their **phone's normal camera app** at the code — no
   need to open the app first. Their phone recognizes it as a link and
   offers to open it, which lands them straight on the Check-In page with
   the section already identified. They just type their Student ID and hit
   Check In. (The in-app camera on the Check-In page, and a manual
   code-entry fallback, still work too, for anyone who'd rather not leave
   the app or can't get a clean scan.)
4. *Attendance Records* tab: filter by section, view the log, and download
   an Excel file with two sheets — a raw log and a Present/Absent summary
   pivoted by date.

## ⚠️ Required setup: BASE_URL

For a phone's camera app to be able to open the barcode as a link, the QR
code has to encode an address that phone can actually reach — near the top
of `app.py`:

```python
BASE_URL = "http://192.168.1.23:8501"  # <-- CHANGE THIS
```

- **Same Wi-Fi network** (most common for a classroom): set this to your
  computer's local network IP, not `localhost`. Find it with `ipconfig` on
  Windows (look for "IPv4 Address" under your Wi-Fi adapter) or
  `ifconfig`/`ip a` on Mac/Linux. Then run Streamlit so it's reachable on
  the network: `streamlit run app.py --server.address 0.0.0.0`
- **Deployed publicly** (Streamlit Community Cloud, your own server, etc.):
  use that public `https://` URL instead — this also works over cellular
  data, not just the same Wi-Fi.

If `BASE_URL` is wrong (e.g. still `localhost`, or points to an address the
phone can't reach), the phone's camera will show a link it can't open, or
open it and fail to load. The Generate Barcode tab prints the exact link
being encoded, underneath the QR image, so you can double check it opens
correctly on your own phone before class.

## Notes / things to know

- **Password**: the Teacher Dashboard is gated by a single shared password,
  set at the top of `app.py`:
  ```python
  TEACHER_PASSWORD = "changeme123"
  ```
  Change this before sharing the app's link with students — it's basic
  protection, not production-grade auth.
- **Barcode format**: this uses QR codes rather than a linear (1D) barcode
  like Code128, and encodes a real URL rather than plain text — that's what
  lets a phone's own camera app recognize it and offer to open it directly.
  QR codes also scan far more reliably from a phone camera photo than 1D
  codes, and can be decoded with OpenCV alone with no extra system
  dependencies. If you specifically need a 1D barcode for existing scanner
  hardware, this can be swapped for the `python-barcode` package — just ask.
- **Camera access** requires HTTPS (or `localhost`). If you deploy this
  behind plain HTTP, browsers will block the camera and students will need
  to use the manual code-entry fallback, which always works.
- **One barcode per section, not per day**: the same code is reused for
  every session. Attendance is de-duplicated per (section, student, date),
  so it's safe to reuse the same barcode class after class. The tradeoff is
  that a student who isn't present could still check in if someone shares
  the code/photo with them — there's no way to fully prevent that without
  adding something like daily-rotating codes or geolocation, which isn't
  implemented here but could be added.
- **Storage**: everything lives in a local SQLite file, `attendance.db`,
  created automatically next to these scripts on first run.
