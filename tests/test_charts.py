import streamlit as st
import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest


def test_dashboard_renders_plotly_figures_with_text_summaries(monkeypatch):
    figures = []
    monkeypatch.setattr(
        st,
        "plotly_chart",
        lambda figure, **kwargs: figures.append(figure),
    )
    app = AppTest.from_string(
        """
from components.charts import render_compatibility_charts

render_compatibility_charts(
    {"love": 82, "personality": 91, "zodiac": 74},
    {"Communication": 88, "Trust": 76},
)
"""
    ).run()

    assert not app.exception
    assert len(figures) == 2
    assert all(isinstance(figure, go.Figure) for figure in figures)
    assert list(figures[0].data[0].x) == ["Name", "Personality", "Zodiac"]
    assert list(figures[0].data[0].y) == [82, 91, 74]
    assert list(figures[1].data[0].r) == [88, 76, 88]
    assert any("Text summary" in item.value for item in app.caption)
