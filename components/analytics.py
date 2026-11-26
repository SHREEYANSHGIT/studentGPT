from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st

from retrieval.retriever import get_student_catalog
from utils.ui import render_kpi_cards, render_page_header


def _style_plotly(fig):
    """Applies consistent dark navy/charcoal transparent styling to Plotly charts."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#E2E8F0",
        title_font=dict(size=15, color="#F8FAFC"),
        margin=dict(l=16, r=16, t=44, b=16),
        xaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.12)"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.12)"),
    )
    return fig


def render_analytics_page() -> None:
    """Renders real-data student analytics charts using Plotly."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    render_page_header(
        badge="Academic Intelligence",
        title="Student Performance Analytics",
        subtitle="Visual insights generated exclusively from verified uploaded records in Qdrant Cloud.",
    )

    try:
        students = get_student_catalog(limit=2000)
    except Exception as exc:
        st.warning(f"Could not connect to Qdrant Cloud: {exc}")
        return

    if not students:
        st.info("No uploaded student records found yet. Upload documents first to unlock analytics.")
        return

    df = pd.DataFrame(students)
    df_cgpa = df[df["cgpa"].notna()].copy()

    avg_cgpa = f"{df_cgpa['cgpa'].mean():.2f}" if not df_cgpa.empty else "N/A"
    max_cgpa = f"{df_cgpa['cgpa'].max():.2f}" if not df_cgpa.empty else "N/A"
    backlog_count = int(df["backlogs"].fillna(0).gt(0).sum()) if "backlogs" in df.columns else 0

    render_kpi_cards(
        [
            {"label": "Students Indexed", "value": len(df), "hint": "Across uploaded files", "icon": "👥", "accent": "blue"},
            {"label": "Average CGPA", "value": avg_cgpa, "hint": "Mean academic score", "icon": "📐", "accent": "violet"},
            {"label": "Highest CGPA", "value": max_cgpa, "hint": "Department peak", "icon": "🏆", "accent": "cyan"},
            {"label": "Active Backlogs", "value": backlog_count, "hint": "Students needing support", "icon": "⚠️", "accent": "amber"},
        ]
    )

    c1, c2 = st.columns(2, gap="medium")

    with c1:
        with st.container(border=True):
            st.markdown("#### 📊 CGPA Distribution")
            if not df_cgpa.empty:
                fig_cgpa = px.histogram(
                    df_cgpa,
                    x="cgpa",
                    nbins=10,
                    color_discrete_sequence=["#6366F1"],
                    labels={"cgpa": "CGPA", "count": "Students"},
                )
                fig_cgpa.update_traces(marker_line_color="#A5B4FC", marker_line_width=1)
                st.plotly_chart(_style_plotly(fig_cgpa), use_container_width=True)
            else:
                st.info("No numeric CGPA values extracted from uploaded documents yet.")

    with c2:
        with st.container(border=True):
            st.markdown("#### 🏛️ Department-Wise Breakdown")
            dept_counts = df["department"].fillna("Unknown").value_counts().reset_index()
            dept_counts.columns = ["Department", "Students"]
            fig_dept = px.pie(
                dept_counts,
                names="Department",
                values="Students",
                hole=0.58,
                color_discrete_sequence=["#3B82F6", "#8B5CF6", "#06B6D4", "#6366F1", "#10B981"],
            )
            fig_dept.update_traces(textposition="inside", textinfo="percent+label")
            fig_dept.update_layout(showlegend=True, legend=dict(orientation="h", y=-0.12))
            st.plotly_chart(_style_plotly(fig_dept), use_container_width=True)

    c3, c4 = st.columns(2, gap="medium")

    with c3:
        with st.container(border=True):
            st.markdown("#### 📅 Semester-Wise Performance")
            df_sem = df_cgpa[df_cgpa["semester"] != "Unknown"].copy()
            if not df_sem.empty:
                sem_perf = df_sem.groupby("semester", as_index=False)["cgpa"].mean().sort_values("semester")
                sem_perf["cgpa"] = sem_perf["cgpa"].round(2)
                fig_sem = px.line(
                    sem_perf,
                    x="semester",
                    y="cgpa",
                    markers=True,
                    color_discrete_sequence=["#06B6D4"],
                    labels={"semester": "Semester", "cgpa": "Average CGPA"},
                )
                fig_sem.update_traces(line_width=3, marker_size=9)
                st.plotly_chart(_style_plotly(fig_sem), use_container_width=True)
            else:
                st.info("Need records with both Semester and CGPA to plot semester performance.")

    with c4:
        with st.container(border=True):
            st.markdown("#### 🏆 Top-Performing Students")
            if not df_cgpa.empty:
                top_df = df_cgpa.sort_values(by="cgpa", ascending=False).head(10).copy()
                top_df["Label"] = top_df["student_name"] + " (" + top_df["student_id"].astype(str) + ")"
                fig_top = px.bar(
                    top_df.sort_values(by="cgpa", ascending=True),
                    x="cgpa",
                    y="Label",
                    orientation="h",
                    color="cgpa",
                    color_continuous_scale=["#3B82F6", "#8B5CF6"],
                    labels={"cgpa": "CGPA", "Label": ""},
                )
                fig_top.update_layout(coloraxis_showscale=False)
                st.plotly_chart(_style_plotly(fig_top), use_container_width=True)
            else:
                st.info("No CGPA data available to rank students.")

    all_skills = []
    for sk_list in df["skills"]:
        if isinstance(sk_list, list):
            all_skills.extend(sk_list)

    if all_skills:
        with st.container(border=True):
            st.markdown("#### 💻 Most Common Technical Skills")
            skill_counts = Counter(all_skills).most_common(12)
            sk_df = pd.DataFrame(skill_counts, columns=["Skill", "Students"])
            fig_sk = px.bar(
                sk_df,
                x="Skill",
                y="Students",
                color_discrete_sequence=["#8B5CF6"],
            )
            st.plotly_chart(_style_plotly(fig_sk), use_container_width=True)
