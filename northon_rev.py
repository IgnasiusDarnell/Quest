import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime
import uuid

# ================== PAGE CONFIG ==================
st.set_page_config(
    page_title="Norton Score",
    page_icon="🩺",
    layout="centered",
)

# ================== STORAGE (robust untuk Streamlit Cloud) ==================
def _first_writable_dir(candidates):
    for p in candidates:
        try:
            p.mkdir(parents=True, exist_ok=True)
            # uji tulis
            tf = p / (".__wtest__" + uuid.uuid4().hex)
            tf.write_text("ok", encoding="utf-8")
            tf.unlink(missing_ok=True)
            return p
        except Exception:
            continue
    return None

CANDIDATES = [
    Path("data"),                       # lokal/dev
    Path("/tmp/norton"),                # Streamlit Cloud: writable (TIDAK persisten)
    Path.home() / ".cache" / "norton", # sering writable
]

DATA_DIR = _first_writable_dir(CANDIDATES)
if DATA_DIR is None:
    st.error("Tidak menemukan direktori yang bisa ditulis. Cek permission/setting server.")
    st.stop()

CSV_PATH = DATA_DIR / "norton_records.csv"
XLSX_PATH = DATA_DIR / "norton_records.xlsx"
st.caption(f"📁 Data akan disimpan ke: `{DATA_DIR}`")

# ================== QUESTIONS ==================
QUESTIONS = {
    "Kondisi Fisik": [("Baik", 4), ("Lumayan", 3), ("Buruk", 2), ("Sangat buruk", 1)],
    "Kesadaran": [("Kompos mentis", 4), ("Apatis", 3), ("Konfusio/Soporous", 2), ("Stupor/Koma", 1)],
    "Aktivitas": [("Ambulan", 4), ("Ambulan dengan bantuan", 3), ("Hanya bisa duduk", 2), ("Tiduran", 1)],
    "Mobilitas": [("Bergerak bebas", 4), ("Sedikit terbatas", 3), ("Sangat terbatas", 2), ("Tak bisa bergerak", 1)],
    "Inkontinensia": [("Tidak", 4), ("Kadang-kadang", 3), ("Sering inkontinensia urin", 2), ("Inkontinensia alvi et urin", 1)],
}

def kategori(total: int) -> str:
    if total >= 14:
        return "Risiko kecil sekali / tidak terjadi"
    if 12 <= total <= 13:
        return "Risiko sedang"
    return "Risiko tinggi"

# ================== STATE PRIMER ==================
if "answers" not in st.session_state:
    st.session_state.answers = {}  # simpan label jawaban per-pertanyaan
if "reset_counter" not in st.session_state:
    st.session_state.reset_counter = 0  # berubah => semua key widget jadi baru

rid = st.session_state.reset_counter
ID_PREFIX = f"idcard__{rid}"      # prefix unik untuk input identitas
Q_PREFIX  = f"question__{rid}"    # prefix unik untuk radio pertanyaan

# ================== HEADER ==================
st.title("🩺 Norton Score – Penilaian Risiko Luka Tekan")
st.caption("Kuesioner, perhitungan skor, klasifikasi otomatis, dan rekap CSV/Excel.")

# ================== IDENTITAS ==================
with st.container():
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        patient_id_val = st.text_input(
            "ID/Nama Pasien (opsional)",
            key=f"{ID_PREFIX}__patient_id"
        )
    with c2:
        assessor_val = st.text_input(
            "Pemeriksa (opsional)",
            key=f"{ID_PREFIX}__assessor"
        )
    with c3:
        st.text_input(
            "Waktu (otomatis)",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            disabled=True,
            key=f"{ID_PREFIX}__ts"
        )

st.markdown("")

# ================== FORM PERTANYAAN ==================
for q, opts in QUESTIONS.items():
    st.markdown(f"**{q}**")
    labels = [o[0] for o in opts]
    prev_val = st.session_state.answers.get(q, None)

    # Kompatibel: Streamlit baru (bisa index=None) & lama (pakai placeholder "(pilih)")
    try:
        # Streamlit >= 1.28: index=None valid (radio tanpa seleksi awal)
        val = st.radio(
            " ",
            options=labels,
            index=(labels.index(prev_val) if prev_val in labels else None),
            horizontal=True,
            label_visibility="collapsed",
            key=f"{Q_PREFIX}__{q}",
        )
        # Jika user belum pilih (di versi lama, tidak akan terjadi di blok try ini)
        if val is None or (prev_val is None and val not in labels):
            pass
    except TypeError:
        # Fallback utk versi lama: pakai placeholder
        labels_with_placeholder = ["(pilih)"] + labels
        default_index = 0 if prev_val is None else labels_with_placeholder.index(prev_val) if prev_val in labels_with_placeholder else 0
        val = st.radio(
            " ",
            options=labels_with_placeholder,
            index=default_index,
            horizontal=True,
            label_visibility="collapsed",
            key=f"{Q_PREFIX}__{q}",
        )
        if val == "(pilih)":
            val = None

    # Simpan jawaban hanya jika user memilih
    if val is not None and val in labels:
        st.session_state.answers[q] = val

# ================== ACTION BUTTONS ==================
colA, colB, colC = st.columns([1, 1, 1])

def do_reset():
    """Reset total: kosongkan jawaban & bangun ulang semua widget dengan key baru."""
    st.session_state.answers = {}
    st.session_state.reset_counter += 1  # ganti prefix -> semua key widget berubah
    st.rerun()

with colA:
    st.button("↺ Reset", type="secondary", use_container_width=True, on_click=do_reset)

with colB:
    submit_click = st.button("✅ Hitung & Simpan", type="primary", use_container_width=True)

with colC:
    st.write("")

# ================== ON SUBMIT ==================
if submit_click:
    # Validasi: semua pertanyaan harus terjawab
    if len(st.session_state.answers) < len(QUESTIONS):
        st.error("⚠️ Harap isi semua pertanyaan terlebih dahulu.")
    else:
        # Konversi label → skor
        numeric = {}
        for q, opts in QUESTIONS.items():
            label_to_score = dict(opts)
            numeric[q] = label_to_score[st.session_state.answers[q]]

        total = sum(numeric.values())
        cat = kategori(total)

        # KPI Cards sederhana
        k1, k2, k3 = st.columns(3)
        k1.metric("Total Skor", total)
        k2.metric("Kategori", cat)
        k3.metric("Tercatat", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        # Rekam data (baris)
        record = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "patient_id": (patient_id_val or "").strip(),
            "assessor": (assessor_val or "").strip(),
            "total_norton": total,
            "kategori_norton": cat,
        }
        for q in QUESTIONS.keys():
            record[q] = numeric[q]

        # Tulis CSV (append jika sudah ada)
        row_df = pd.DataFrame([record])
        try:
            if CSV_PATH.exists():
                row_df.to_csv(CSV_PATH, mode="a", index=False, header=False, encoding="utf-8")
            else:
                row_df.to_csv(CSV_PATH, index=False, encoding="utf-8")
        except Exception as e:
            st.error(f"Gagal menulis CSV: {e}")
            st.stop()

        # Refresh Excel dari CSV
        try:
            df_all = pd.read_csv(CSV_PATH, encoding="utf-8")
        except Exception as e:
            st.error(f"Gagal membaca CSV: {e}")
            st.stop()

        try:
            with pd.ExcelWriter(XLSX_PATH, engine="openpyxl") as writer:
                df_all.to_excel(writer, index=False, sheet_name="Rekap")
        except Exception as e:
            st.warning(f"Gagal menulis Excel: {e}")

        # Rincian jawaban
        with st.expander("🔎 Rincian Jawaban"):
            st.write(f"**ID/Nama Pasien:** {record['patient_id'] or '-'}")
            st.write(f"**Pemeriksa:** {record['assessor'] or '-'}")
            st.markdown("---")
            for q in QUESTIONS.keys():
                st.write(f"- {q}: **{numeric[q]}**")

        # Download buttons
        d1, d2 = st.columns(2)
        with d1:
            try:
                st.download_button(
                    "⬇️ Download Rekap (CSV)",
                    data=CSV_PATH.read_bytes(),
                    file_name=CSV_PATH.name,
                    mime="text/csv",
                    use_container_width=True
                )
            except Exception as e:
                st.warning(f"Download CSV gagal: {e}")
        with d2:
            try:
                st.download_button(
                    "⬇️ Download Rekap (Excel)",
                    data=XLSX_PATH.read_bytes(),
                    file_name=XLSX_PATH.name,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            except Exception as e:
                st.warning(f"Download Excel gagal: {e}")

# ================== SIDEBAR ==================
with st.sidebar:
    st.subheader("ℹ️ Panduan Singkat")
    st.markdown(
        "- Pilih **1 opsi** untuk tiap aspek (1–4).\n"
        "- Klik **Hitung & Simpan** untuk merekap ke CSV/Excel.\n"
        "- Gunakan **Reset** untuk mengosongkan semua jawaban.\n"
        f"- File tersimpan di folder: **{DATA_DIR}**."
    )
    st.markdown("---")
    st.markdown("**Interpretasi**")
    st.markdown(
        "- **≥ 14**: Risiko kecil sekali / tidak terjadi\n"
        "- **12–13**: Risiko sedang\n"
        "- **< 12**: Risiko tinggi"
    )
