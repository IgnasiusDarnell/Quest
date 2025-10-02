import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime
import uuid

# ================== PAGE CONFIG ==================
st.set_page_config(page_title="Skor Iskemia Hachinski", page_icon="🧠", layout="centered")

# ================== STORAGE (robust untuk Streamlit Cloud) ==================
def _first_writable_dir(candidates):
    for p in candidates:
        try:
            p.mkdir(parents=True, exist_ok=True)
            # uji tulis
            testfile = p / (".__wtest__" + uuid.uuid4().hex)
            testfile.write_text("ok", encoding="utf-8")
            testfile.unlink(missing_ok=True)
            return p
        except Exception:
            continue
    return None

CANDIDATES = [
    Path("data"),                          # lokal/dev
    Path("/tmp/hachinski"),                # Streamlit Cloud: writable (TIDAK persisten)
    Path.home() / ".cache" / "hachinski",  # sering writable
]

DATA_DIR = _first_writable_dir(CANDIDATES)
if DATA_DIR is None:
    st.error("Tidak menemukan direktori yang bisa ditulis. Cek permission/setting server.")
    st.stop()

CSV_PATH = DATA_DIR / "hachinski_records.csv"
XLSX_PATH = DATA_DIR / "hachinski_records.xlsx"
st.caption(f"📁 Data akan disimpan ke: `{DATA_DIR}`")

# ================== HACHINSKI ITEMS ==================
HACHINSKI_ITEMS = [
    ("Awitan mendadak", 2),
    ("Memburuk bertingkat (seperti anak tangga)", 1),
    ("Keluhan somatik", 1),
    ("Inkontinensia emosional", 1),
    ("Riwayat / terdapat hipertensi", 1),
    ("Riwayat stroke", 2),
    ("Gejala neurologik fokal", 2),
    ("Tanda neurologik fokal", 2),
]

def interpretasi_hachinski(total: int) -> str:
    return "Konsisten dengan demensia multi-infark" if total >= 4 else "Tidak konsisten (cenderung non-vaskular)"

# ================== STATE ==================
if "reset_counter" not in st.session_state:
    st.session_state.reset_counter = 0
rid = st.session_state.reset_counter
PREFIX = f"hachi__{rid}"

# ================== HEADER ==================
st.title("🧠 Skor Iskemia Hachinski")
st.caption("Jawab setiap item dengan **Ya / Tidak**. Jika Ya, skor sesuai tabel akan dijumlahkan otomatis.")

# ================== IDENTITAS ==================
with st.container():
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        patient_id_val = st.text_input("ID/Nama Pasien (opsional)", key=f"{PREFIX}__patient")
    with c2:
        assessor_val = st.text_input("Pemeriksa (opsional)", key=f"{PREFIX}__assessor")
    with c3:
        st.text_input("Waktu (otomatis)", datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      disabled=True, key=f"{PREFIX}__ts")

st.markdown("")

# ================== FORM HACHINSKI ==================
total = 0
answers = {}

st.subheader("Kuesioner Hachinski")
for label, score in HACHINSKI_ITEMS:
    val = st.radio(
        f"{label} (+{score})",
        options=["Tidak", "Ya"],
        horizontal=True,
        key=f"{PREFIX}__{label}"
    )
    answers[label] = val
    if val == "Ya":
        total += score

# ================== BUTTONS ==================
colA, colB, colC = st.columns([1, 1, 1])

def do_reset():
    st.session_state.reset_counter += 1
    st.rerun()

with colA:
    st.button("↺ Reset", type="secondary", use_container_width=True, on_click=do_reset)
with colB:
    submit_click = st.button("✅ Hitung & Simpan", type="primary", use_container_width=True)
with colC:
    st.write("")

# ================== ON SUBMIT ==================
if submit_click:
    interp = interpretasi_hachinski(total)

    k1, k2, k3 = st.columns(3)
    k1.markdown(f"<span style='font-size:0.9em;'>Total Hachinski</span><br>"
                f"<span style='font-size:1.5em; font-weight:bold;'>{total}</span>", unsafe_allow_html=True)
    k2.markdown(f"<span style='font-size:0.9em;'>Interpretasi</span><br>"
                f"<span style='font-size:1.1em;'>{interp}</span>", unsafe_allow_html=True)
    k3.markdown(f"<span style='font-size:0.9em;'>Tercatat</span><br>"
                f"<span style='font-size:1.1em;'>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</span>",
                unsafe_allow_html=True)

    # Rekam data
    record = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "patient_id": (patient_id_val or "").strip(),
        "assessor": (assessor_val or "").strip(),
        "total_hachinski": total,
        "interpretasi": interp,
    }
    for label, _ in HACHINSKI_ITEMS:
        record[f"item::{label}"] = answers[label]

    row_df = pd.DataFrame([record])
    # Tulis CSV (append jika sudah ada)
    if CSV_PATH.exists():
        row_df.to_csv(CSV_PATH, mode="a", index=False, header=False, encoding="utf-8")
    else:
        row_df.to_csv(CSV_PATH, index=False, encoding="utf-8")

    # Refresh Excel dari CSV
    df_all = pd.read_csv(CSV_PATH, encoding="utf-8")
    try:
        # openpyxl diperlukan untuk Excel
        with pd.ExcelWriter(XLSX_PATH, engine="openpyxl") as w:
            df_all.to_excel(w, index=False, sheet_name="Rekap")
    except Exception as e:
        st.warning(f"Gagal menulis Excel: {e}")

    # Rincian Jawaban
    with st.expander("🔎 Rincian Jawaban"):
        st.write(f"**ID/Nama Pasien:** {record['patient_id'] or '-'}")
        st.write(f"**Pemeriksa:** {record['assessor'] or '-'}")
        st.markdown("---")
        for label, score in HACHINSKI_ITEMS:
            st.write(f"- {label}: **{answers[label]}**  (+{score if answers[label] == 'Ya' else 0})")

    # Download Buttons
    d1, d2 = st.columns(2)
    with d1:
        try:
            st.download_button("⬇️ Rekap (CSV)", CSV_PATH.read_bytes(), CSV_PATH.name, "text/csv",
                               use_container_width=True)
        except Exception as e:
            st.warning(f"Download CSV gagal: {e}")
    with d2:
        try:
            st.download_button("⬇️ Rekap (Excel)", XLSX_PATH.read_bytes(), XLSX_PATH.name,
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)
        except Exception as e:
            st.warning(f"Download Excel gagal: {e}")

# ================== SIDEBAR ==================
with st.sidebar:
    st.subheader("ℹ️ Panduan Singkat")
    st.markdown(
        "- Jawab setiap item dengan **Ya / Tidak**.\n"
        "- Klik **Hitung & Simpan** untuk merekap hasil.\n"
        "- Gunakan **Reset** untuk mengosongkan seluruh jawaban.\n"
        "- File hasil otomatis tersimpan di folder yang tertera di atas."
    )
    st.markdown("---")
    st.markdown("**Interpretasi:**")
    st.markdown("- **Total ≥ 4** → konsisten dengan **demensia multi-infark**")
