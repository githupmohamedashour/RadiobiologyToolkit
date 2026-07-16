"""Module 5 — References: consolidated scientific sources for every model
used throughout the toolkit."""

from __future__ import annotations

import streamlit as st

from assets.css.theme import inject_theme
from components.sidebar import render_sidebar
from components.navbar import page_header
from components.cards import card

st.set_page_config(page_title="References", page_icon="📚", layout="wide")
settings = render_sidebar()
inject_theme(dark_mode=settings["dark_mode"], force_mobile_layout=(settings.get("layout") == "mobile"))
page_header("References", "Scientific literature underlying every calculation in this toolkit", badge="MODULE 5")

sections = {
    "Linear-Quadratic Model, BED & EQD2": [
        "Fowler JF. The linear-quadratic formula and progress in fractionated radiotherapy. Br J Radiol. 1989;62(740):679-694.",
        "ICRU Report 83. Prescribing, Recording, and Reporting Photon-Beam Intensity-Modulated Radiation Therapy (IMRT). 2010.",
        "ICRU Report 91. Prescribing, Recording, and Reporting of Stereotactic Treatments with Small Photon Beams. 2017.",
        "Bentzen SM, Dörr W, Gahbauer R, et al. Bioeffect modeling and equieffective dose concepts in radiation oncology. Radiother Oncol. 2012;105(3):266-268.",
        "Joiner MC, van der Kogel A (eds). Basic Clinical Radiobiology, 5th Edition. CRC Press, 2018.",
    ],
    "Treatment Gap Compensation & Repopulation": [
        "Royal College of Radiologists (RCR). The Timely Delivery of Radical Radiotherapy: Guidelines for the Management of Unscheduled Treatment Interruptions, 4th Edition, 2019.",
        "Withers HR, Taylor JM, Maciejewski B. The hazard of accelerated tumor clonogen repopulation during radiotherapy. Acta Oncol. 1988;27(2):131-146.",
        "Fowler JF. Rapid repopulation in radiotherapy: a debate on mechanism. Int J Radiat Biol. 1991;59(4):1017-1024.",
    ],
    "Re-irradiation & Organ Tolerance": [
        "Marks LB, Yorke ED, Jackson A, et al. Use of Normal Tissue Complication Probability Models in the Clinic (QUANTEC). Int J Radiat Oncol Biol Phys. 2010;76(3 Suppl):S10-S19.",
        "Nieder C, Milas L, Ang KK. Tissue tolerance to reirradiation. Semin Radiat Oncol. 2000;10(3):200-209.",
        "Emami B, Lyman J, Brown A, et al. Tolerance of normal tissue to therapeutic irradiation. Int J Radiat Oncol Biol Phys. 1991;21(1):109-122.",
    ],
    "DVH, TCP & NTCP Models": [
        "Niemierko A, Goitein M. Modeling of normal tissue response to radiation: the critical volume model. Radiother Oncol. 1993;29(3):291-299.",
        "Niemierko A. Reporting and analyzing dose distributions: a concept of equivalent uniform dose. Med Phys. 1997;24(1):103-110.",
        "Lyman JT. Complication probability as assessed from dose-volume histograms. Radiat Res Suppl. 1985;8:S13-S19.",
        "Kutcher GJ, Burman C. Calculation of complication probability factors for non-uniform normal tissue irradiation: the effective volume method. Int J Radiat Oncol Biol Phys. 1989;16(6):1623-1630.",
        "Burman C, Kutcher GJ, Emami B, Goitein M. Fitting of normal tissue tolerance data to an analytic function. Int J Radiat Oncol Biol Phys. 1991;21(1):123-135.",
        "Okunieff P, Morgan D, Niemierko A, Suit HD. Radiation dose-response of human tumors. Int J Radiat Oncol Biol Phys. 1995;32(4):1227-1237.",
    ],
    "Clinical Guidelines & Protocols": [
        "AAPM Task Group 101. Stereotactic body radiation therapy. Med Phys. 2010;37(8):4078-4101.",
        "AAPM Task Group 166. The use and QA of biologically related models for treatment planning. 2012.",
        "RTOG protocols (Radiation Therapy Oncology Group), various.",
        "ESTRO Guidelines, European Society for Radiotherapy and Oncology, various.",
        "NCCN Clinical Practice Guidelines in Oncology, various.",
    ],
}

for section, refs in sections.items():
    with card(section):
        for ref in refs:
            st.markdown(f"- {ref}")

st.caption(
    "This reference list is provided for context and education. Always consult the primary "
    "literature and your institution's protocols before clinical decision-making."
)
