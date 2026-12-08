from datetime import date, datetime, time, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, Table

from components.dashboard import build_compatibility_report
from core.geocoding import Birthplace
from core.vedic_astrology import BirthChart, MoonPosition
import reports.pdf_generator as pdf_module
from reports.pdf_generator import PDFGenerator


def _fake_birth_chart(
    birth_date,
    birth_time,
    city,
    country,
    *,
    fold=None,
    known_rasi=None,
    selected_birthplace=None,
):
    sign = "Mesham" if city == "Chennai" else "Meenam"
    if known_rasi is not None:
        sign = known_rasi
    return BirthChart(
        birth_date,
        birth_time,
        selected_birthplace
        or Birthplace(city, country, 13.08, 80.27, "Asia/Kolkata"),
        MoonPosition(
            datetime.combine(birth_date, birth_time, tzinfo=timezone.utc),
            15.0,
            24.0,
            sign,
        ),
        sign,
        (sign,),
        "manual" if known_rasi is not None else "exact",
    )


@pytest.fixture
def compatibility_bundle(monkeypatch):
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    return build_compatibility_report(
        "Alex",
        "Jordan",
        date(1990, 3, 21),
        date(1992, 7, 23),
        time(10, 30),
        time(12, 45),
        "Chennai",
        "India",
        "Mumbai",
        "India",
    )


def _capture_report_content(monkeypatch):
    original_build = pdf_module.SimpleDocTemplate.build
    content = []
    charts = []

    def collect_content(document, flowables, **kwargs):
        def collect(flowable):
            if isinstance(flowable, Paragraph):
                content.append(flowable.getPlainText())
            elif isinstance(flowable, Table):
                for row in flowable._cellvalues:
                    for cell in row:
                        if isinstance(cell, (Paragraph, Table)):
                            collect(cell)
            elif isinstance(flowable, pdf_module._ScoreBarChart):
                charts.append(flowable)

        for flowable in flowables:
            collect(flowable)
        return original_build(document, flowables, **kwargs)

    monkeypatch.setattr(pdf_module.SimpleDocTemplate, "build", collect_content)
    return content, charts


def test_generates_pdf_bytes_from_existing_engine_results(compatibility_bundle):
    pdf = PDFGenerator().generate_report(
        compatibility_bundle.first_name,
        compatibility_bundle.second_name,
        compatibility_bundle,
        generated_at=date(2025, 6, 15),
    )

    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF-")
    assert b"%%EOF" in pdf[-32:]
    assert len(pdf) > 2_000
    assert pdf.count(b"/Type /Page") >= 3


def test_report_uses_janma_rasi_without_unavailable_personality(
    compatibility_bundle,
    monkeypatch,
):
    content, charts = _capture_report_content(monkeypatch)
    pdf = PDFGenerator().generate_report(
        compatibility_bundle.first_name,
        compatibility_bundle.second_name,
        compatibility_bundle,
        generated_at=date(2025, 6, 15),
    )
    report_text = " ".join(content)

    assert pdf.startswith(b"%PDF-")
    assert compatibility_bundle.rasi_comparison.first.janma_rasi in report_text
    assert compatibility_bundle.rasi_comparison.second.janma_rasi in report_text
    assert "Vedic Janma Rasi" in report_text
    assert "Basic Rasi compatibility result (unscored)" in report_text
    assert "PARTICIPANT 1" in report_text
    assert "PARTICIPANT 2" in report_text
    assert "March 21, 1990" in report_text
    assert "Chennai, India" in report_text
    assert "Asia/Kolkata" in report_text
    assert "Calculated from exact birth time" in report_text
    assert "Swiss Ephemeris" in report_text
    assert any(line.startswith("First participant:") for line in content)
    assert any(line.startswith("Second participant:") for line in content)
    assert len(charts) == 1
    assert charts[0].scores == (
        ("Name connection", compatibility_bundle.love["score"]),
    )
    assert pdf.count(b"/Type /Page") >= 3
    assert "Zodiac details" not in report_text
    assert "Personality" not in report_text


def test_report_cover_preserves_uncertain_rasi_details(monkeypatch):
    content, _ = _capture_report_content(monkeypatch)
    pdf = PDFGenerator().generate_report(
        "Alex",
        "Jordan",
        {
            "love": {"score": 82},
            "rasi_comparison": {
                "first": {
                    "janma_rasi": None,
                    "possible_rasis": ["Simmam", "Kanni"],
                    "source": "uncertain",
                    "birth_date": "2024-01-02",
                    "birth_time": None,
                    "city": "Chennai",
                    "country": "India",
                    "timezone_name": "Asia/Kolkata",
                },
                "second": {
                    "janma_rasi": "Meenam",
                    "possible_rasis": ["Meenam"],
                    "source": "manual",
                    "birth_date": "1992-07-23",
                    "birth_time": None,
                    "city": "Mumbai",
                    "country": "India",
                    "timezone_name": "Asia/Kolkata",
                },
            },
            "insights": {
                "overall_score": 82,
                "engine_scores": {"love": 82},
            },
        },
        generated_at=date(2025, 1, 2),
    )

    report_text = " ".join(content)
    assert pdf.startswith(b"%PDF-")
    assert "Possible Rasis: Simmam, Kanni" in report_text
    assert "Uncertain without exact birth time" in report_text
    assert "Unknown birth time" in report_text
    assert "cannot be confirmed" in report_text
    assert "Meenam" in report_text


def test_pdf_page_chrome_has_brand_header_and_page_number():
    canvas = Mock()
    document = SimpleNamespace(
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        page=3,
    )

    PDFGenerator()._draw_footer(canvas, document)

    assert "LoveSync" in [
        call.args[2] for call in canvas.drawString.call_args_list
    ]
    assert "Compatibility reflection" in [
        call.args[2] for call in canvas.drawRightString.call_args_list
    ]
    assert "Page 3" in [
        call.args[2] for call in canvas.drawRightString.call_args_list
    ]


def test_accepts_mapping_results_and_unicode_participant_names():
    results = {
        "love": {"score": 82},
        "personality": {
            "score": 90,
            "matching_traits": ["Communication", "Trust"],
            "differing_traits": ["Lifestyle"],
            "trait_scores": {"Communication": 95},
        },
        "rasi_comparison": {
            "first": {
                "janma_rasi": "Mesham",
                "birth_date": "1990-03-21",
                "birth_time": "10:30:00",
                "city": "Chennai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
            "second": {
                "janma_rasi": "Meenam",
                "birth_date": "1992-07-23",
                "birth_time": "12:45:00",
                "city": "Mumbai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
            "limitation": "No traditional Rasi compatibility score.",
        },
        "insights": {
            "overall_score": 81,
            "engine_scores": {
                "love": 82,
                "personality": 90,
            },
            "summary": "A thoughtful mix of shared ground and differences.",
            "strongest_areas": ["Communication"],
            "preference_differences": ["Lifestyle"],
            "positive_insights": ["You share a warm connection."],
            "neutral_insights": ["Keep learning about each other."],
            "improvement_insights": ["Make room for different routines."],
            "suggestions": ["Plan a weekly check-in."],
        },
    }

    pdf = PDFGenerator().generate_report(
        "Renée", "Søren", results, generated_at=date(2025, 1, 2)
    )

    assert pdf.startswith(b"%PDF-")
    assert b"%%EOF" in pdf[-32:]


def test_report_content_includes_scores_personality_rasis_and_insights(
    monkeypatch,
):
    results = {
        "love": {"score": 82},
        "personality": {
            "score": 90,
            "matching_traits": ["Communication", "Trust"],
            "differing_traits": ["Lifestyle"],
            "trait_scores": {"Communication": 95},
        },
        "rasi_comparison": {
            "first": {
                "janma_rasi": "Mesham",
                "birth_date": "1990-03-21",
                "birth_time": "10:30:00",
                "city": "Chennai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
            "second": {
                "janma_rasi": "Meenam",
                "birth_date": "1992-07-23",
                "birth_time": "12:45:00",
                "city": "Mumbai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
        },
        "insights": {
            "overall_score": 81,
            "engine_scores": {
                "love": 82,
                "personality": 90,
            },
            "summary": "A thoughtful mix of shared ground and differences.",
            "strongest_areas": ["Communication"],
            "preference_differences": ["Lifestyle"],
            "positive_insights": ["You share a warm connection."],
            "neutral_insights": ["Keep learning about each other."],
            "improvement_insights": ["Make room for different routines."],
            "suggestions": ["Plan a weekly check-in."],
        },
    }
    original_build = pdf_module.SimpleDocTemplate.build
    content = []

    def collect_content(document, flowables, **kwargs):
        def collect(flowable):
            if isinstance(flowable, Paragraph):
                content.append(flowable.getPlainText())
            elif isinstance(flowable, Table):
                for row in flowable._cellvalues:
                    for cell in row:
                        if isinstance(cell, (Paragraph, Table)):
                            collect(cell)

        for flowable in flowables:
            collect(flowable)
        return original_build(document, flowables, **kwargs)

    monkeypatch.setattr(pdf_module.SimpleDocTemplate, "build", collect_content)
    pdf = PDFGenerator().generate_report(
        "Alex", "Jordan", results, generated_at=date(2025, 1, 2)
    )
    report_text = " ".join(content)

    assert pdf.startswith(b"%PDF-")
    for expected in (
        "Alex",
        "Jordan",
        "NAME CONNECTION",
        "82%",
        "90%",
        "Personality strengths",
        "Communication",
        "Lifestyle",
        "Mesham",
        "Meenam",
        "Positive insights",
        "Plan a weekly check-in.",
        "entertainment and reflection only",
    ):
        assert expected in report_text


def test_missing_or_malformed_optional_results_still_generate_a_report():
    pdf = PDFGenerator().generate_report(
        "Sam",
        "Taylor",
        {
            "love": {"score": True},
            "personality": {
                "matching_traits": "not a list",
                "trait_scores": {"Trust": 101},
            },
            "rasi_comparison": {"first": "not a mapping"},
            "insights": {
                "overall_score": 101,
                "suggestions": "not a list",
            },
        },
        generated_at=date(2025, 1, 2),
    )

    assert pdf.startswith(b"%PDF-")
    assert b"%%EOF" in pdf[-32:]


def test_pdf_summary_explains_unknown_time_and_possible_rasis():
    summary = PDFGenerator._rasi_summary(
        {
            "first": {
                "janma_rasi": None,
                "possible_rasis": ["Simmam", "Kanni"],
                "source": "uncertain",
                "birth_date": "2024-01-02",
                "birth_time": None,
                "city": "Chennai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
            "second": {
                "janma_rasi": "Meenam",
                "possible_rasis": ["Meenam"],
                "source": "manual",
                "birth_date": "1992-07-23",
                "birth_time": None,
                "city": "Mumbai",
                "country": "India",
                "timezone_name": "Asia/Kolkata",
            },
        }
    )

    assert "possible Rasis: Simmam, Kanni" in summary
    assert "manually selected" in summary
    assert "unknown birth time" in summary
    assert "cannot be confirmed" in summary


@pytest.mark.parametrize(
    ("first_name", "second_name", "error"),
    [
        (" ", "Jordan", ValueError),
        ("Alex", "", ValueError),
        (None, "Jordan", TypeError),
        ("Alex", 42, TypeError),
    ],
)
def test_rejects_invalid_participant_names(first_name, second_name, error):
    with pytest.raises(error):
        PDFGenerator().generate_report(
            first_name, second_name, None
        )


def test_rejects_non_date_generation_override():
    with pytest.raises(TypeError, match="must be a date"):
        PDFGenerator().generate_report(
            "Alex", "Jordan", None, generated_at="2025-01-02"
        )


def test_generates_unavailable_sections_when_results_are_missing():
    pdf = PDFGenerator().generate_report(
        "Alex", "Jordan", None, generated_at=date(2025, 1, 2)
    )

    assert pdf.startswith(b"%PDF-")
    assert b"%%EOF" in pdf[-32:]
