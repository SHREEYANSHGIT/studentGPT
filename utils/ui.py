import html
import streamlit as st


def render_html(raw_html: str) -> None:
    """
    Renders raw HTML safely via st.markdown by stripping leading indentation
    and blank lines so CommonMark never misinterprets indented HTML as a code block.
    """
    compact = "\n".join(line.strip() for line in raw_html.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def render_page_header(badge: str, title: str, subtitle: str, right_pill: str = "") -> None:
    """Renders a modern AI SaaS page header banner with pill badge, live dot, and gradient title."""
    right_html = (
        f'<div class="page-header-pill"><span class="pulse-dot"></span>{html.escape(right_pill)}</div>'
        if right_pill
        else ""
    )
    render_html(
        f"""
        <div class="page-header-card">
            <div class="page-header-top">
                <span class="page-badge">{html.escape(badge)}</span>
                {right_html}
            </div>
            <h1 class="page-title">{html.escape(title)}</h1>
            <p class="page-subtitle">{html.escape(subtitle)}</p>
        </div>
        """
    )


def render_section_header(title: str, tag: str = "") -> None:
    """Renders a sleek section header with optional right-aligned micro-badge."""
    tag_html = f'<span class="micro-pill">{html.escape(tag)}</span>' if tag else ""
    render_html(
        f"""
        <div class="section-row-header">
            <span class="section-row-title">{html.escape(title)}</span>
            {tag_html}
        </div>
        """
    )


def render_kpi_cards(items: list[dict]) -> None:
    """
    Renders responsive glassmorphic KPI cards with specular top highlights and icon badges.
    Each item dict accepts: label, value, hint, icon, accent ('blue'|'violet'|'cyan'|'emerald'|'amber').
    """
    cards_html = []
    for item in items:
        accent = item.get("accent", "blue")
        icon = html.escape(str(item.get("icon", "✦")))
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "0")))
        hint = html.escape(str(item.get("hint", "")))
        cards_html.append(
            f'<div class="kpi-card kpi-{accent}">'
            f'<div class="kpi-top"><span class="kpi-label">{label}</span><span class="kpi-icon-badge kpi-badge-{accent}">{icon}</span></div>'
            f'<div class="kpi-value">{value}</div>'
            f'<div class="kpi-hint">{hint}</div>'
            f"</div>"
        )

    render_html(f'<div class="kpi-grid">{"".join(cards_html)}</div>')
