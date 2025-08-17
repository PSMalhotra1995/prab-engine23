
import json
import streamlit as st
from prab.engine.generator import Fields, generate_outputs

st.set_page_config(page_title="PRAB v23 – CUH Neurosurgery", layout="wide")

# Header (logo left + title; CUH text to the right)
col1, col2 = st.columns([3,1], gap="large")
with col1:
    hc1, hc2 = st.columns([1,6])
    with hc1:
        st.image("assets/prab_logo.png", use_column_width='auto')
    with hc2:
        st.markdown("### PRAB v23 — Registrar-grade triage assistant")
        st.caption("Cambridge University Hospitals (CUH) — Neurosurgery")
with col2:
    st.markdown("<div style='text-align:right;font-weight:600;font-size:18px;'>CUH</div>", unsafe_allow_html=True)

st.divider()

# Session-only API key input (not used directly here, but available for later OpenAI integration)
api_key = st.text_input("OpenAI API key (session only)", type="password", help="Used only for this session; not stored.")
if api_key:
    st.session_state["api_key"] = api_key

st.subheader("Referral Inputs")
with st.form("referral_form", clear_on_submit=False):
    age = st.text_input("Age (years) — optional; leave blank if not provided")
    presenting = st.text_area("Presenting complaint + duration", height=80)
    pmh = st.text_area("PMH", height=60, help="Past medical history relevant to neurosurgical decision-making")
    mh = st.text_area("MH (neurosurgically relevant only: anticoagulants/antiplatelets, antiepileptics, steroids, chemo/RT)", height=60)
    sh = st.text_area("SH (functional baseline)", height=60)
    oe = st.text_area("O/e (GCS + relevant neuro findings)", height=80)
    imaging = st.text_area("Imaging summary", height=80)

    flags_col1, flags_col2 = st.columns(2)
    with flags_col1:
        infection_suspected = st.checkbox("Infection suspected? (abscess/discitis/wound infection)", value=False)
    with flags_col2:
        op_considered = st.checkbox("Operative path being considered?", value=False)

    labs = {}
    if infection_suspected:
        st.markdown("**Infection bundle** — only if infection suspected")
        ib1, ib2, ib3, ib4 = st.columns(4)
        with ib1:
            labs["CRP"] = st.text_input("CRP")
        with ib2:
            labs["WCC"] = st.text_input("WCC")
        with ib3:
            labs["Temperature"] = st.text_input("Temperature")
        with ib4:
            labs["Blood cultures"] = st.selectbox("Blood cultures taken?", ["", "Yes", "No"])

    if op_considered:
        st.markdown("**Pre-op bundle** — only if operative path considered")
        pb1, pb2, pb3, pb4 = st.columns(4)
        with pb1:
            labs["FBC"] = st.text_input("FBC (e.g., Hb/WCC/Plt or 'available')")
        with pb2:
            labs["Coag"] = st.text_input("Coag (PT/APTT/INR or 'available')")
        with pb3:
            labs["U&E"] = st.text_input("U&E (e.g., Cr/eGFR or 'available')")
        with pb4:
            labs["Group & Save"] = st.text_input("Group & Save (e.g., 'sent' or 'available')")

    # DOAC last dose/time only if operative path considered AND on DOAC
    mh_lower = mh.lower()
    on_doac = any(w in mh_lower for w in ["apixaban","rivaroxaban","edoxaban","dabigatran"])
    if op_considered and on_doac:
        labs["DOAC last dose/time"] = st.text_input("DOAC last dose/time")

    submitted = st.form_submit_button("Update Inputs")

# Action buttons
btn1, btn2 = st.columns(2)
with btn1:
    gen_summary = st.button("Generate Summary / Missing Info", use_container_width=True)
# Determine if final button should be disabled based on current missing info
fields = Fields(
    age=age or "",
    presenting=presenting or "",
    pmh=pmh or "",
    mh=mh or "",
    sh=sh or "",
    oe=oe or "",
    imaging=imaging or "",
    flags={"infection_suspected": infection_suspected, "op_considered": op_considered},
    labs=labs
)
outputs = generate_outputs(fields)
missing_list = [m.strip() for m in outputs["missing"].splitlines() if m.strip()]
with btn2:
    gen_final = st.button("Generate Final Triage + Plan", use_container_width=True, disabled=bool(missing_list))

# Display
if gen_summary:
    st.markdown("#### Summary / Missing Info")
    st.code(outputs["summary_only"], language="markdown")
    if missing_list:
        st.info("Add the missing items above to enable the final triage + plan.")

if gen_final and not missing_list:
    st.markdown("#### Final Triage + Plan")
    st.code(outputs["final"], language="markdown")
