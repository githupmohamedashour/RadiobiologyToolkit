"""Standard bottom toolbar present on every module: Print / PDF / Excel / CSV /
Reset. Centralizes the export wiring so pages just supply their data."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cards import card
from components.print_buttons import print_toolbar
from components.report_generator import build_pdf_report, build_excel_report, build_csv_export


def export_and_reset_toolbar(
    module_name: str,
    module_title: str,
    patient: dict[str, Any],
    calculation_rows: list[tuple[str, str]],
    equations: list[str],
    interpretation: str,
    recommendations: str,
    references: list[str],
    extra_sheets: dict[str, pd.DataFrame] | None = None,
    reset_keys: list[str] | None = None,
) -> None:
    settings = st.session_state.get("settings", {"institution_name": "Radiotherapy Department"})

    with card("Report, Export & Print"):
        print_toolbar(module_name)
        st.write("")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            pdf_bytes = build_pdf_report(
                module_title, settings.get("institution_name", ""), patient,
                calculation_rows, equations, interpretation, recommendations, references,
            )
            st.download_button(
                "📄 Generate PDF", data=pdf_bytes, file_name=f"{module_name}_report.pdf",
                mime="application/pdf", use_container_width=True,
            )
        with c2:
            xlsx_bytes = build_excel_report(module_title, patient, calculation_rows, extra_sheets)
            st.download_button(
                "📊 Export Excel", data=xlsx_bytes, file_name=f"{module_name}_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with c3:
            csv_bytes = build_csv_export(calculation_rows)
            st.download_button(
                "📑 Export CSV", data=csv_bytes, file_name=f"{module_name}_report.csv",
                mime="text/csv", use_container_width=True,
            )
        with c4:
            if st.button("↺ Reset Module", use_container_width=True):
                for k in (reset_keys or []):
                    st.session_state.pop(k, None)
                st.rerun()
