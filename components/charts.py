"""Accessible Plotly visualizations for the LoveSync dashboard."""

from __future__ import annotations

from typing import Mapping, Optional

import plotly.graph_objects as go
import streamlit as st


_PALETTE = ("#8E4967", "#77628E", "#427F78")
_ACCENT = "#A96C86"


def render_compatibility_charts(
    engine_scores: Mapping[str, int],
    trait_scores: Optional[Mapping[str, int]] = None,
) -> None:
    """Render responsive component-score and personality-trait charts."""
    is_dark_theme = st.context.theme.type == "dark"
    foreground = "#F7EDF2" if is_dark_theme else "#514454"
    if engine_scores:
        labels = {
            "love": "Name",
            "personality": "Personality",
        }
        names = [labels.get(key, key.title()) for key in engine_scores]
        scores = list(engine_scores.values())
        text_summary = ", ".join(
            f"{name}: {score}%" for name, score in zip(names, scores)
        )
        figure = go.Figure(
            go.Bar(
                x=names,
                y=scores,
                text=[f"{score}%" for score in scores],
                textposition="outside",
                cliponaxis=False,
                marker={
                    "color": [_PALETTE[index % len(_PALETTE)] for index in range(len(names))],
                    "line": {"width": 0},
                    "cornerradius": 10,
                },
                hovertemplate="%{x}: %{y}%<extra></extra>",
            )
        )
        figure.update_layout(
            height=330,
            margin={"l": 16, "r": 16, "t": 28, "b": 12},
            bargap=0.38,
            showlegend=False,
            transition={"duration": 420, "easing": "cubic-in-out"},
            font={"color": foreground},
            hoverlabel={
                "bgcolor": "#332536" if is_dark_theme else "#FFFFFF",
                "font": {"color": foreground},
            },
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis={
                "range": [0, 100],
                "dtick": 20,
                "ticksuffix": "%",
                "gridcolor": "rgba(130,105,130,0.18)",
                "zeroline": False,
            },
            xaxis={"showgrid": False, "zeroline": False},
        )
        with st.container(
            border=True,
            key="compatibility_chart_card",
        ):
            st.subheader(
                "Compatibility by perspective",
                icon=":material/bar_chart:",
            )
            st.plotly_chart(
                figure,
                width="stretch",
                config={"displayModeBar": "hover", "displaylogo": False},
                key="compatibility_scores_chart",
                alt=f"Calculated scores for {' and '.join(names)}.",
            )
            st.caption(f"Text summary: {text_summary}.")

    if trait_scores:
        traits = list(trait_scores)
        scores = list(trait_scores.values())
        text_summary = ", ".join(
            f"{trait}: {score}%"
            for trait, score in zip(traits, scores)
        )
        figure = go.Figure(
            go.Scatterpolar(
                r=scores + [scores[0]],
                theta=traits + [traits[0]],
                fill="toself",
                fillcolor="rgba(169,108,134,0.20)",
                line={"color": _ACCENT, "width": 2.5},
                marker={"color": _ACCENT, "size": 6},
                hovertemplate="%{theta}: %{r}%<extra></extra>",
                name="Trait alignment",
            )
        )
        figure.update_layout(
            height=390,
            margin={"l": 54, "r": 54, "t": 42, "b": 42},
            showlegend=False,
            transition={"duration": 420, "easing": "cubic-in-out"},
            font={"color": foreground},
            hoverlabel={
                "bgcolor": "#332536" if is_dark_theme else "#FFFFFF",
                "font": {"color": foreground},
            },
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            polar={
                "radialaxis": {
                    "visible": True,
                    "range": [0, 100],
                    "dtick": 20,
                    "ticksuffix": "%",
                    "gridcolor": "rgba(130,105,130,0.22)",
                    "linecolor": "rgba(130,105,130,0.2)",
                },
                "angularaxis": {
                    "gridcolor": "rgba(130,105,130,0.16)",
                    "linecolor": "rgba(130,105,130,0.2)",
                },
            },
        )
        with st.container(
            border=True,
            key="personality_chart_card",
        ):
            st.subheader(
                "Personality alignment",
                icon=":material/insights:",
            )
            st.plotly_chart(
                figure,
                width="stretch",
                config={"displayModeBar": "hover", "displaylogo": False},
                key="personality_alignment_chart",
                alt="Personality alignment across assessed relationship traits.",
            )
            st.caption(f"Text summary: {text_summary}.")
