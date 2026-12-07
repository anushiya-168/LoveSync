from datetime import date

import pytest
from reportlab.platypus import Paragraph, Table

from components.dashboard import build_compatibility_report
from core.personality import PersonalityMatcher
import reports.pdf_generator as pdf_module
from reports.pdf_generator import PDFGenerator


@pytest.fixture
def compatibility_bundle():
    answers = {
        question.question_id: "medium"
        for question in PersonalityMatcher().get_questions()
    }
    return build_compatibility_report(
        "Alex",
        "Jordan",
        date(1990, 3, 21),
        date(1992, 7, 23),
        answers,
        dict(answers),
    )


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
    assert b"/Type /Page" in pdf


def test_accepts_mapping_results_and_unicode_participant_names():
    results = {
        "love": {"score": 82},
        "personality": {
            "score": 90,
            "matching_traits": ["Communication", "Trust"],
            "differing_traits": ["Lifestyle"],
            "trait_scores": {"Communication": 95},
        },
        "zodiac": {
            "score": 71,
            "sign1": "Cancer",
            "sign2": "Pisces",
            "element1": "Water",
            "element2": "Water",
            "modality1": "Cardinal",
            "modality2": "Mutable",
            "strengths": ["Emotional understanding"],
            "challenges": ["Different decision-making pace"],
        },
        "insights": {
            "overall_score": 81,
            "engine_scores": {
                "love": 82,
                "personality": 90,
                "zodiac": 71,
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


def test_report_content_includes_scores_personality_zodiac_and_insights(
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
        "zodiac": {
            "score": 71,
            "sign1": "Cancer",
            "sign2": "Pisces",
            "element1": "Water",
            "element2": "Water",
            "modality1": "Cardinal",
            "modality2": "Mutable",
            "strengths": ["Emotional understanding"],
            "challenges": ["Different decision-making pace"],
        },
        "insights": {
            "overall_score": 81,
            "engine_scores": {
                "love": 82,
                "personality": 90,
                "zodiac": 71,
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
        "Overall",
        "81%",
        "82%",
        "90%",
        "71%",
        "Personality strengths",
        "Communication",
        "Lifestyle",
        "Cancer",
        "Pisces",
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
            "zodiac": {"sign1": "Aries", "strengths": "not a list"},
            "insights": {
                "overall_score": 101,
                "suggestions": "not a list",
            },
        },
        generated_at=date(2025, 1, 2),
    )

    assert pdf.startswith(b"%PDF-")
    assert b"%%EOF" in pdf[-32:]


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
