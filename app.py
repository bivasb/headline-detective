"""Streamlit front end. The browser submits to the detective via A2A."""
import asyncio
import json

import streamlit as st

from headline_detective.a2a_client import collect_task, status_text
from headline_detective.config import Settings
from headline_detective.fixtures import SAMPLES
from headline_detective.schemas import HeadlineRequest, Report

st.set_page_config(page_title="Headline Detective", page_icon="🔎", layout="wide")
st.title("Headline Detective")
st.caption("Trace a financial headline to listed companies. Separate explicit mentions from possible exposure.")
with st.sidebar:
    st.header("Investigation settings")
    mode = st.radio("Mode", ["demo", "live"], format_func=lambda x: "Free demo" if x == "demo" else "Live · GPT-5 nano + SEC")
    st.caption("Demo uses fictional announcements and a small illustrative ticker registry. Live uses one model request and the SEC directory.")
    st.markdown("[SEC directory documentation](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)")
    st.markdown("**Architecture** · LangGraph / A2A / SSE")

sample = st.selectbox("Try an illustrative headline", ["Custom headline", *SAMPLES])
if st.session_state.get("selected_sample") != sample:
    st.session_state["selected_sample"] = sample
    st.session_state["headline"] = "" if sample == "Custom headline" else sample
headline = st.text_area("Headline to investigate", key="headline", max_chars=1000, height=100)
if st.button("Investigate", type="primary", use_container_width=True):
    st.session_state.pop("report", None)
    st.session_state.pop("trace", None)
    events = []
    try:
        request = HeadlineRequest(headline=headline, mode=mode)
        with st.status("Investigating headline...", expanded=True) as status:
            def on_event(event):
                events.append(event)
                description = status_text(event)
                if description:
                    st.text(description)

            payload = asyncio.run(collect_task(Settings.load().detective_url, request.model_dump(), on_event))
            st.session_state.report = Report.model_validate(payload).model_dump()
            st.session_state.trace = events
            status.update(label="Investigation complete", state="complete")
    except Exception:
        st.error("Investigation failed. Check the headline, local agent services, and live credentials.")
if "report" in st.session_state:
    report = Report.model_validate(st.session_state.report)
    findings = report.resolution.findings
    st.divider()
    st.subheader("Investigation results")
    st.text(report.headline)
    if report.mode == "demo":
        st.info("Illustrative demo — not current market news.")
    cols = st.columns(4)
    cols[0].metric("Direct mentions", sum(f.candidate.relevance == "direct" for f in findings))
    cols[1].metric("Indirect hypotheses", sum(f.candidate.relevance == "indirect" for f in findings))
    cols[2].metric("Unique matches", sum(f.status == "matched" for f in findings))
    cols[3].metric("Model calls", report.usage.calls)
    for relevance, title in [("direct", "Direct · stated in headline"), ("indirect", "Indirect · unverified exposure")]:
        st.subheader(title)
        subset = [f for f in findings if f.candidate.relevance == relevance]
        if not subset:
            st.caption("No candidates.")
        for finding in subset:
            with st.container(border=True):
                left, right = st.columns([3, 1])
                left.text(finding.candidate.company)
                right.text(finding.status.upper())
                st.text("Headline evidence: " + finding.candidate.evidence)
                st.text(finding.candidate.rationale)
                if finding.listings:
                    st.dataframe([{"Ticker": row.ticker, "Company": row.company, "Exchange": row.exchange,
                                   "SEC CIK": row.cik} for row in finding.listings], hide_index=True)
                else:
                    st.caption("No exact directory match. No ticker substituted.")
    if report.resolution.source.startswith("https://www.sec.gov/"):
        st.markdown("[Ticker directory source](" + report.resolution.source + ")")
    else:
        st.text("Source: " + report.resolution.source)
    st.caption("Directory retrieved: " + report.resolution.retrieved_at)
    for warning in report.warnings + report.resolution.warnings:
        st.caption(warning)
    st.caption(f"Tokens: {report.usage.input_tokens:,} in / {report.usage.output_tokens:,} out")
    with st.expander("A2A protocol trace"):
        st.json(st.session_state.trace)
    st.download_button("Export JSON report", json.dumps(report.model_dump(), indent=2),
                       file_name="headline-detective.json", mime="application/json")
