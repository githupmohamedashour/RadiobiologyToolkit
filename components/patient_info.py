"""Patient Information card, present on every module page. Data lives in
st.session_state['patient'] so it persists across pages within a session."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date

import streamlit as st

from components.cards import card

PATIENT_KEY = "patient"


@dataclass
class PatientInfo:
    patient_id: str = ""
    initials: str = ""
    sex: str = "Not specified"
    date_of_birth: date | None = None
    diagnosis: str = ""
    referring_physician: str = ""
    treatment_site: str = ""
    plan_date: date | None = None


def get_patient() -> PatientInfo:
    if PATIENT_KEY not in st.session_state:
        st.session_state[PATIENT_KEY] = PatientInfo()
    return st.session_state[PATIENT_KEY]


def patient_info_card() -> PatientInfo:
    """Render the editable patient info card and return the current values."""
    p = get_patient()
    with card("Patient Information"):
        c1, c2, c3 = st.columns(3)
        with c1:
            p.patient_id = st.text_input("Patient ID", value=p.patient_id, key="pt_id")
            p.sex = st.selectbox(
                "Sex", ["Not specified", "Male", "Female"],
                index=["Not specified", "Male", "Female"].index(p.sex),
                key="pt_sex",
            )
        with c2:
            p.initials = st.text_input("Initials", value=p.initials, key="pt_initials")
            p.diagnosis = st.text_input("Diagnosis", value=p.diagnosis, key="pt_dx")
        with c3:
            p.treatment_site = st.text_input("Treatment Site", value=p.treatment_site, key="pt_site")
            p.referring_physician = st.text_input(
                "Referring Physician", value=p.referring_physician, key="pt_ref"
            )
    st.session_state[PATIENT_KEY] = p
    return p


def patient_info_dict() -> dict:
    return asdict(get_patient())
