import streamlit as st
import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest


def test_dashboard_renders_plotly_figures_with_text_summaries(monkeypatch):
    figures = []
    descriptions = []

    def capture_chart(figure, **kwargs):
        figures.append(figure)
        descriptions.append(kwargs["alt"])

    monkeypatch.setattr(
        st,
        "plotly_chart",
        capture_chart,
    )
    app = AppTest.from_string(
        """
from components.charts import render_compatibility_charts

render_compatibility_charts(
    {"love": 82, "personality": 91},
    {"Communication": 88, "Trust": 76},
)
"""
    ).run()

    assert not app.exception
    assert len(figures) == 2
    assert all(isinstance(figure, go.Figure) for figure in figures)
    assert list(figures[0].data[0].x) == ["Name", "Personality"]
    assert list(figures[0].data[0].y) == [82, 91]
    assert figures[0].layout.transition.duration == 420
    assert figures[0].layout.transition.easing == "cubic-in-out"
    assert list(figures[1].data[0].r) == [88, 76, 88]
    assert descriptions == [
        "Calculated scores for Name and Personality.",
        "Personality alignment across assessed relationship traits.",
    ]
    assert any("Text summary" in item.value for item in app.caption)
