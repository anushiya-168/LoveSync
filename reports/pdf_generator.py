"""Generate polished, downloadable LoveSync compatibility reports."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime, time
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Mapping, Optional, Protocol, Sequence

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


_PLUM = colors.HexColor("#3D2D3B")
_BERRY = colors.HexColor("#714258")
_SCORE = colors.HexColor("#8E4967")
_BLUSH = colors.HexColor("#F5EFF7")
_CREAM = colors.HexColor("#FFFAF8")
_TEXT = colors.HexColor("#3D2D3B")
_MUTED = colors.HexColor("#746A78")
_BORDER = colors.HexColor("#E5D6E6")
_FONT_FAMILY = "LoveSyncVera"
_FONT_REGULAR = "LoveSyncVera"
_FONT_BOLD = "LoveSyncVera-Bold"
_FONT_ITALIC = "LoveSyncVera-Italic"
_FONT_BOLD_ITALIC = "LoveSyncVera-BoldItalic"
_RASI_SOURCE_LABELS = {
    "exact": "Calculated from exact birth time",
    "date_based": "Calculated from the full local birth date",
    "manual": "Manually selected",
    "uncertain": "Uncertain without exact birth time",
}


class _CompatibilityResults(Protocol):
    """Structural type accepted for the dashboard's result bundle."""

    love: object
    personality: object
    rasi_comparison: object
    insights: object


def _register_fonts() -> set[int]:
    """Register ReportLab's bundled Unicode-capable Vera font family."""
    font_directory = Path(reportlab.__file__).resolve().parent / "fonts"
    font_files = (
        (_FONT_REGULAR, "Vera.ttf"),
        (_FONT_BOLD, "VeraBd.ttf"),
        (_FONT_ITALIC, "VeraIt.ttf"),
        (_FONT_BOLD_ITALIC, "VeraBI.ttf"),
    )
    for font_name, filename in font_files:
        if font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(
                TTFont(font_name, str(font_directory / filename))
            )
    pdfmetrics.registerFontFamily(
        _FONT_FAMILY,
        normal=_FONT_REGULAR,
        bold=_FONT_BOLD,
        italic=_FONT_ITALIC,
        boldItalic=_FONT_BOLD_ITALIC,
    )
    font = pdfmetrics.getFont(_FONT_REGULAR)
    return set(font.face.charWidths)


_SUPPORTED_CHARACTERS = _register_fonts()


class _ScoreBarChart(Flowable):
    """Draw a compact, printable bar chart from reported component scores."""

    def __init__(self, scores: Mapping[str, Optional[int]]) -> None:
        super().__init__()
        self.scores = tuple(scores.items())
        self._row_height = 0.34 * inch
        self.height = max(1, len(self.scores)) * self._row_height

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = avail_width
        return self.width, self.height

    def draw(self) -> None:
        label_width = min(1.65 * inch, self.width * 0.32)
        value_width = min(0.7 * inch, self.width * 0.16)
        bar_x = label_width + 7
        bar_width = max(1, self.width - bar_x - value_width - 12)
        canvas = self.canv

        for index, (label, score) in enumerate(self.scores):
            center_y = self.height - (index + 0.5) * self._row_height
            canvas.setFillColor(_TEXT)
            canvas.setFont(_FONT_REGULAR, 8.5)
            canvas.drawString(0, center_y - 3, label)

            canvas.setFillColor(_BLUSH)
            canvas.roundRect(bar_x, center_y - 4, bar_width, 8, 4, fill=1, stroke=0)
            if score is not None:
                canvas.setFillColor(_SCORE)
                canvas.roundRect(
                    bar_x,
                    center_y - 4,
                    bar_width * score / 100,
                    8,
                    4,
                    fill=1,
                    stroke=0,
                )

            canvas.setFillColor(_TEXT)
            canvas.setFont(_FONT_BOLD, 8.5)
            canvas.drawRightString(
                self.width,
                center_y - 3,
                f"{score}%" if score is not None else "N/A",
            )


class PDFGenerator:
    """Create downloadable PDF reports from LoveSync engine results.

    Missing result sections and malformed optional fields are displayed as
    unavailable rather than preventing a report from being produced. Names
    and the generation date are required to create a useful report.
    """

    DISCLAIMER = (
        "Name and personality scores are for entertainment and reflection "
        "only. Janma Rasis are calculated using Lahiri sidereal Moon "
        "positions. A basic Rasi comparison is not a porutham score or full "
        "Kundali match. Unknown birth time can leave the Rasi uncertain."
    )

    def __init__(self) -> None:
        """Prepare consistent typography and styles for each report."""
        sample_styles = getSampleStyleSheet()
        self._styles = {
            "title": ParagraphStyle(
                "LoveSyncTitle",
                parent=sample_styles["Title"],
                fontName=_FONT_BOLD,
                fontSize=25,
                leading=30,
                textColor=colors.white,
                alignment=TA_LEFT,
                spaceAfter=2,
            ),
            "cover_eyebrow": ParagraphStyle(
                "LoveSyncCoverEyebrow",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=8,
                leading=11,
                textColor=_BERRY,
                alignment=TA_CENTER,
                spaceAfter=3,
            ),
            "cover_date": ParagraphStyle(
                "LoveSyncCoverDate",
                parent=sample_styles["Normal"],
                fontName=_FONT_REGULAR,
                fontSize=9,
                leading=12,
                textColor=_MUTED,
                alignment=TA_CENTER,
            ),
            "cover_name": ParagraphStyle(
                "LoveSyncCoverName",
                parent=sample_styles["Heading2"],
                fontName=_FONT_BOLD,
                fontSize=16,
                leading=20,
                textColor=_PLUM,
                spaceAfter=5,
            ),
            "cover_label": ParagraphStyle(
                "LoveSyncCoverLabel",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=7,
                leading=9,
                textColor=_BERRY,
                spaceBefore=5,
                spaceAfter=1,
            ),
            "cover_detail": ParagraphStyle(
                "LoveSyncCoverDetail",
                parent=sample_styles["Normal"],
                fontName=_FONT_REGULAR,
                fontSize=8,
                leading=11,
                textColor=_TEXT,
            ),
            "cover_rasi": ParagraphStyle(
                "LoveSyncCoverRasi",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=11,
                leading=14,
                textColor=_SCORE,
            ),
            "subtitle": ParagraphStyle(
                "LoveSyncSubtitle",
                parent=sample_styles["Normal"],
                fontName=_FONT_REGULAR,
                fontSize=10,
                leading=14,
                textColor=colors.white,
            ),
            "body": ParagraphStyle(
                "LoveSyncBody",
                parent=sample_styles["BodyText"],
                fontName=_FONT_REGULAR,
                fontSize=9.5,
                leading=14,
                textColor=_TEXT,
                spaceAfter=5,
            ),
            "section": ParagraphStyle(
                "LoveSyncSection",
                parent=sample_styles["Heading2"],
                fontName=_FONT_BOLD,
                fontSize=13,
                leading=17,
                textColor=_PLUM,
                spaceBefore=11,
                spaceAfter=6,
                keepWithNext=True,
            ),
            "bullet": ParagraphStyle(
                "LoveSyncBullet",
                parent=sample_styles["BodyText"],
                fontName=_FONT_REGULAR,
                fontSize=9.2,
                leading=13,
                textColor=_TEXT,
                leftIndent=13,
                firstLineIndent=-9,
                spaceAfter=3,
            ),
            "score_label": ParagraphStyle(
                "LoveSyncScoreLabel",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=7.5,
                leading=10,
                textColor=_MUTED,
                alignment=TA_CENTER,
            ),
            "score_value": ParagraphStyle(
                "LoveSyncScoreValue",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=16,
                leading=21,
                textColor=_SCORE,
                alignment=TA_CENTER,
            ),
            "score_label_featured": ParagraphStyle(
                "LoveSyncFeaturedScoreLabel",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=7.5,
                leading=10,
                textColor=colors.white,
                alignment=TA_CENTER,
            ),
            "score_value_featured": ParagraphStyle(
                "LoveSyncFeaturedScoreValue",
                parent=sample_styles["Normal"],
                fontName=_FONT_BOLD,
                fontSize=18,
                leading=22,
                textColor=colors.white,
                alignment=TA_CENTER,
            ),
            "small": ParagraphStyle(
                "LoveSyncSmall",
                parent=sample_styles["Normal"],
                fontName=_FONT_REGULAR,
                fontSize=8,
                leading=11,
                textColor=_MUTED,
            ),
            "trait": ParagraphStyle(
                "LoveSyncTrait",
                parent=sample_styles["Normal"],
                fontName=_FONT_REGULAR,
                fontSize=8.5,
                leading=11,
                textColor=_TEXT,
            ),
            "disclaimer": ParagraphStyle(
                "LoveSyncDisclaimer",
                parent=sample_styles["Normal"],
                fontName=_FONT_ITALIC,
                fontSize=8,
                leading=11,
                textColor=_MUTED,
                alignment=TA_CENTER,
            ),
        }

    def generate_report(
        self,
        first_name: str,
        second_name: str,
        results: Optional[Mapping[str, object] | _CompatibilityResults],
        generated_at: Optional[date] = None,
    ) -> bytes:
        """Build a PDF report and return its bytes.

        Args:
            first_name: Display name of the first participant.
            second_name: Display name of the second participant.
            results: A dashboard result bundle, mapping, or ``None``.
            generated_at: Optional date override, useful for reproducible
                reports and tests.

        Raises:
            TypeError: If a name is not a string or the date is invalid.
            ValueError: If either participant name is blank.
        """
        first = self._validate_name(first_name, "First")
        second = self._validate_name(second_name, "Second")
        report_date = generated_at or date.today()
        if not isinstance(report_date, date):
            raise TypeError("Report generation date must be a date.")

        root = self._to_mapping(results)
        love = self._to_mapping(root.get("love"))
        personality = self._to_mapping(root.get("personality"))
        rasi_comparison = self._to_mapping(root.get("rasi_comparison"))
        insights = self._to_mapping(root.get("insights"))

        component_scores = {
            "Name connection": self._component_score(
                "love", love, insights
            ),
        }
        if personality:
            component_scores["Personality"] = self._component_score(
                "personality", personality, insights
            )
        stream = BytesIO()
        document = SimpleDocTemplate(
            stream,
            pagesize=letter,
            rightMargin=0.65 * inch,
            leftMargin=0.65 * inch,
            topMargin=0.72 * inch,
            bottomMargin=0.68 * inch,
            title="LoveSync Compatibility Report",
            author="LoveSync",
        )
        story = self._build_story(
            first,
            second,
            report_date,
            component_scores,
            rasi_comparison,
            love,
            personality,
            insights,
            document.width,
        )
        document.build(
            story,
            onFirstPage=self._draw_footer,
            onLaterPages=self._draw_footer,
        )
        return stream.getvalue()

    def _build_story(
        self,
        first_name: str,
        second_name: str,
        report_date: date,
        component_scores: Mapping[str, Optional[int]],
        rasi_comparison: Mapping[str, object],
        love: Mapping[str, object],
        personality: Mapping[str, object],
        insights: Mapping[str, object],
        page_width: float,
    ) -> list[Flowable]:
        first_chart = self._to_mapping(rasi_comparison.get("first"))
        second_chart = self._to_mapping(rasi_comparison.get("second"))
        story: list[Flowable] = self._cover_page(
            first_name,
            second_name,
            report_date,
            first_chart,
            second_chart,
            page_width,
        )
        story.extend(
            [
                PageBreak(),
                self._section("Compatibility overview"),
                self._paragraph(
                    "Name and personality scores are shown separately from "
                    "the unscored Vedic Rasi comparison.",
                    "body",
                ),
                self._score_table(component_scores, page_width),
                Spacer(1, 7),
                _ScoreBarChart(component_scores),
                Spacer(1, 7),
            ]
        )

        summary = self._optional_text(insights.get("summary"))
        if summary:
            story.append(self._section("Overall reflection"))
            story.append(self._paragraph(summary, "body"))

        self._append_bullets(
            story,
            "Strongest compatibility areas",
            self._strings(insights.get("strongest_areas")),
            "No standout areas are available in this report.",
        )

        if personality:
            self._append_bullets(
                story,
                "Personality strengths",
                self._strings(personality.get("matching_traits")),
                "No shared personality strengths were reported.",
            )
            self._append_bullets(
                story,
                "Personality differences",
                self._strings(personality.get("differing_traits")),
                "No personality differences were reported.",
            )

            trait_scores = self._trait_scores(
                personality.get("trait_scores")
            )
            if trait_scores:
                story.append(self._section("Personality trait scores"))
                story.append(self._trait_table(trait_scores, page_width))
                story.append(Spacer(1, 5))

        rasi_details = self._rasi_summary(rasi_comparison)
        story.append(self._section("Vedic Janma Rasi (Moon sign)"))
        if rasi_details:
            story.extend(
                self._paragraph(line, "body")
                for line in rasi_details.splitlines()
            )
        else:
            story.append(
                self._paragraph(
                    "Janma Rasi details are not available.",
                    "body",
                )
            )

        self._append_bullets(
            story,
            "Different preferences",
            self._strings(insights.get("preference_differences")),
            "No notable preference differences were reported.",
        )
        for title, field in (
            ("Positive insights", "positive_insights"),
            ("Neutral reflections", "neutral_insights"),
            ("Areas to nurture", "improvement_insights"),
            ("Personalized suggestions", "suggestions"),
        ):
            self._append_bullets(
                story,
                title,
                self._strings(insights.get(field)),
                "No additional details are available.",
            )

        story.extend(
            [
                Spacer(1, 12),
                self._paragraph(self.DISCLAIMER, "disclaimer"),
            ]
        )
        return story

    def _cover_page(
        self,
        first_name: str,
        second_name: str,
        report_date: date,
        first_chart: Mapping[str, object],
        second_chart: Mapping[str, object],
        page_width: float,
    ) -> list[Flowable]:
        card_gap = 12
        card_width = (page_width - card_gap) / 2
        participant_cards = Table(
            [
                [
                    self._participant_card(
                        "Participant 1", first_name, first_chart, card_width
                    ),
                    "",
                    self._participant_card(
                        "Participant 2", second_name, second_chart, card_width
                    ),
                ]
            ],
            colWidths=[card_width, card_gap, card_width],
            hAlign="LEFT",
        )
        participant_cards.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        return [
            Spacer(1, 0.35 * inch),
            self._hero(first_name, second_name, page_width),
            Spacer(1, 0.3 * inch),
            self._paragraph("A PERSONAL CONNECTION REPORT", "cover_eyebrow"),
            self._paragraph(
                f"Prepared {report_date.strftime('%B %d, %Y')}",
                "cover_date",
            ),
            Spacer(1, 0.18 * inch),
            participant_cards,
            Spacer(1, 0.25 * inch),
            self._paragraph(
                "Moon positions use Swiss Ephemeris with Lahiri "
                "(Chitrapaksha) sidereal ayanamsa. Unknown birth time may "
                "leave a Janma Rasi uncertain; possible signs are shown "
                "rather than assumed.",
                "disclaimer",
            ),
        ]

    def _participant_card(
        self,
        participant_label: str,
        name: str,
        details: Mapping[str, object],
        width: float,
    ) -> Table:
        raw_date = details.get("birth_date")
        if isinstance(raw_date, (date, datetime)):
            birth_date = raw_date.strftime("%B %d, %Y")
        elif isinstance(raw_date, str) and raw_date.strip():
            normalized_date = raw_date.strip()
            try:
                birth_date = date.fromisoformat(normalized_date).strftime(
                    "%B %d, %Y"
                )
            except ValueError:
                birth_date = normalized_date
        else:
            birth_date = "Not provided"

        raw_time = details.get("birth_time")
        if isinstance(raw_time, time):
            birth_time = raw_time.strftime("%H:%M:%S")
        elif isinstance(raw_time, str) and raw_time.strip():
            birth_time = raw_time.strip()
        else:
            birth_time = "Unknown birth time"

        location_parts = (
            details.get("city"),
            details.get("state"),
            details.get("country"),
        )
        location = ", ".join(
            str(part).strip()
            for part in location_parts
            if isinstance(part, str) and part.strip()
        ) or "Birthplace unavailable"
        timezone_name = details.get("timezone_name")
        timezone_text = (
            str(timezone_name)
            if isinstance(timezone_name, str) and timezone_name.strip()
            else "Timezone unavailable"
        )

        sign = details.get("janma_rasi")
        possible_rasis = self._strings(details.get("possible_rasis"))
        if isinstance(sign, str) and sign.strip():
            rasi_text = sign.strip()
        elif possible_rasis:
            rasi_text = "Possible Rasis: " + ", ".join(possible_rasis)
        else:
            rasi_text = "Janma Rasi unavailable"
        source = details.get("source")
        source_text = (
            _RASI_SOURCE_LABELS.get(source, "Calculation source unavailable")
            if isinstance(source, str)
            else "Calculation source unavailable"
        )

        rows = [
            [self._paragraph(participant_label.upper(), "cover_eyebrow")],
            [self._paragraph(name, "cover_name")],
            [self._paragraph("BIRTH DETAILS", "cover_label")],
            [
                self._paragraph(
                    f"{birth_date} · {birth_time}",
                    "cover_detail",
                )
            ],
            [self._paragraph(location, "cover_detail")],
            [
                self._paragraph(
                    f"Local timezone: {timezone_text}",
                    "cover_detail",
                )
            ],
            [self._paragraph("VEDIC JANMA RASI", "cover_label")],
            [self._paragraph(rasi_text, "cover_rasi")],
            [self._paragraph(source_text, "cover_detail")],
        ]
        card = Table(rows, colWidths=[width], hAlign="LEFT")
        card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _CREAM),
                    ("BOX", (0, 0), (-1, -1), 0.7, _BORDER),
                    ("ROUNDEDCORNERS", [10, 10, 10, 10]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 13),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                    ("TOPPADDING", (0, 0), (-1, 0), 13),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
                    ("TOPPADDING", (0, 1), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 13),
                ]
            )
        )
        return card

    def _hero(
        self,
        first_name: str,
        second_name: str,
        page_width: float,
    ) -> Table:
        """Create the report's romantic title banner."""
        title = self._paragraph("LoveSync", "title")
        participants = self._paragraph(
            f"A compatibility reflection for {first_name} & {second_name}",
            "subtitle",
        )
        table = Table(
            [[title], [participants]],
            colWidths=[page_width],
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _BERRY),
                    ("LEFTPADDING", (0, 0), (-1, -1), 18),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                    ("TOPPADDING", (0, 0), (-1, 0), 15),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
                    ("TOPPADDING", (0, 1), (-1, 1), 1),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 15),
                ]
            )
        )
        return table

    def _score_table(
        self,
        component_scores: Mapping[str, Optional[int]],
        page_width: float,
    ) -> Table:
        labels = tuple(component_scores.keys())
        scores = tuple(component_scores.values())
        cells = [
            [
                *[
                    self._paragraph(
                        label.upper(),
                        "score_label_featured" if index == 0 else "score_label",
                    )
                    for index, label in enumerate(labels)
                ],
            ],
            [
                *[
                    self._paragraph(
                        f"{score}%" if score is not None else "N/A",
                        (
                            "score_value_featured"
                            if index == 0
                            else "score_value"
                        ),
                    )
                    for index, score in enumerate(scores)
                ],
            ],
        ]
        table = Table(
            cells,
            colWidths=[page_width / len(labels)] * len(labels),
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _BLUSH),
                    ("BACKGROUND", (0, 0), (0, -1), _BERRY),
                    ("BOX", (0, 0), (-1, -1), 0.6, _BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, _BORDER),
                    ("TOPPADDING", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                    ("TOPPADDING", (0, 1), (-1, 1), 2),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
                ]
            )
        )
        return table

    def _trait_table(
        self,
        scores: Sequence[tuple[str, int]],
        page_width: float,
    ) -> Table:
        rows = [
            [
                self._paragraph(self._clean_text(trait), "trait"),
                self._paragraph(f"{score}%", "trait"),
            ]
            for trait, score in scores
        ]
        table = Table(
            rows,
            colWidths=[page_width * 0.78, page_width * 0.22],
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _CREAM),
                    ("TEXTCOLOR", (0, 0), (-1, -1), _TEXT),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("LINEBELOW", (0, 0), (-1, -2), 0.35, _BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return table

    def _append_bullets(
        self,
        story: list[Flowable],
        title: str,
        items: Sequence[str],
        empty_message: str,
    ) -> None:
        story.append(self._section(title))
        if not items:
            story.append(self._paragraph(empty_message, "body"))
            return
        for item in items:
            story.append(
                Paragraph(
                    self._escape(item),
                    self._styles["bullet"],
                    bulletText=self._escape("•"),
                )
            )

    def _section(self, title: str) -> Paragraph:
        return self._paragraph(title, "section")

    def _paragraph(self, text: str, style: str) -> Paragraph:
        return Paragraph(
            self._escape(text),
            self._styles[style],
        )

    def _clean_text(self, text: str) -> str:
        """Replace glyphs missing from the embedded font and escape markup."""
        normalized = " ".join(text.split())
        supported = "".join(
            character
            if ord(character) in _SUPPORTED_CHARACTERS
            else "?"
            for character in normalized
        )
        return escape(supported)

    def _escape(self, text: str) -> str:
        return self._clean_text(text)

    @staticmethod
    def _validate_name(name: str, label: str) -> str:
        if not isinstance(name, str):
            raise TypeError(f"{label} participant name must be a string.")
        name = name.strip()
        if not name:
            raise ValueError(f"{label} participant name cannot be empty.")
        return name

    @staticmethod
    def _to_mapping(value: object) -> Mapping[str, object]:
        if isinstance(value, Mapping):
            return value
        to_dict = getattr(value, "to_dict", None)
        if callable(to_dict):
            converted = to_dict()
            if isinstance(converted, Mapping):
                return converted
        if is_dataclass(value) and not isinstance(value, type):
            converted = asdict(value)
            if isinstance(converted, Mapping):
                return converted
        return {}

    @staticmethod
    def _score(value: object) -> Optional[int]:
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value <= 100
        ):
            return None
        return value

    @classmethod
    def _component_score(
        cls,
        engine_name: str,
        engine: Mapping[str, object],
        insights: Mapping[str, object],
    ) -> Optional[int]:
        engine_scores = cls._to_mapping(insights.get("engine_scores"))
        score = cls._score(engine_scores.get(engine_name))
        return (
            score
            if score is not None
            else cls._score(engine.get("score"))
        )

    @staticmethod
    def _optional_text(value: object) -> str:
        return value.strip() if isinstance(value, str) else ""

    @staticmethod
    def _strings(value: object) -> tuple[str, ...]:
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            return ()
        return tuple(
            item.strip()
            for item in value
            if isinstance(item, str) and item.strip()
        )

    @classmethod
    def _trait_scores(cls, value: object) -> tuple[tuple[str, int], ...]:
        scores = cls._to_mapping(value)
        return tuple(
            (trait, score)
            for trait, raw_score in scores.items()
            if isinstance(trait, str)
            and (score := cls._score(raw_score)) is not None
        )

    @classmethod
    def _rasi_summary(
        cls,
        comparison: Mapping[str, object],
    ) -> str:
        first = cls._to_mapping(comparison.get("first"))
        second = cls._to_mapping(comparison.get("second"))
        if not first or not second:
            return ""

        def participant_details(
            participant: str,
            details: Mapping[str, object],
        ) -> str:
            birth_date = details.get("birth_date", "unavailable")
            birth_time = details.get("birth_time") or "unknown birth time"
            city = details.get("city", "unavailable")
            country = details.get("country", "unavailable")
            timezone_name = details.get("timezone_name", "unavailable")
            sign = details.get("janma_rasi")
            possible_rasis = cls._strings(details.get("possible_rasis"))
            source = details.get("source")
            source_labels = {
                "exact": "calculated from exact birth time",
                "date_based": "calculated from full local birth date",
                "manual": "manually selected",
                "uncertain": "uncertain without exact birth time",
            }
            if isinstance(sign, str):
                rasi_text = sign
            elif possible_rasis:
                rasi_text = "uncertain; possible Rasis: " + ", ".join(
                    possible_rasis
                )
            else:
                rasi_text = "unavailable"
            source_text = (
                source_labels.get(source, "source unavailable")
                if isinstance(source, str)
                else "source unavailable"
            )
            return (
                f"{participant}: {rasi_text} ({source_text}) · "
                f"{birth_date} {birth_time} ({timezone_name}) · "
                f"{city}, {country}"
            )

        lines = [
            f"{participant_details('First participant', first)}\n"
            f"{participant_details('Second participant', second)}"
        ]
        if (
            isinstance(first.get("janma_rasi"), str)
            and isinstance(second.get("janma_rasi"), str)
        ):
            lines.append(
                "Basic Rasi compatibility result (unscored): "
                f"{first['janma_rasi']} and {second['janma_rasi']}."
            )
        else:
            lines.append(
                "An exact Rasi comparison cannot be confirmed for all "
                "participants without exact birth time or a manually "
                "confirmed Rasi."
            )
        lines.append(
            "Moon longitude uses Swiss Ephemeris with Lahiri "
            "(Chitrapaksha) ayanamsa. "
            "No traditional porutham score or full Kundali match is provided."
        )
        return "\n".join(lines)

    def _draw_footer(
        self,
        canvas: Canvas,
        document: SimpleDocTemplate,
    ) -> None:
        """Draw consistent LoveSync headers, footers, and page numbers."""
        canvas.saveState()
        page_width, page_height = document.pagesize
        canvas.setFillColor(_BERRY)
        canvas.setFont(_FONT_BOLD, 8.5)
        canvas.drawString(
            document.leftMargin,
            page_height - 0.42 * inch,
            "LoveSync",
        )
        canvas.setFillColor(_MUTED)
        canvas.setFont(_FONT_REGULAR, 7.5)
        canvas.drawRightString(
            page_width - document.rightMargin,
            page_height - 0.42 * inch,
            "Compatibility reflection",
        )
        canvas.setStrokeColor(_BORDER)
        canvas.setLineWidth(0.6)
        canvas.line(
            document.leftMargin,
            page_height - 0.53 * inch,
            page_width - document.rightMargin,
            page_height - 0.53 * inch,
        )
        canvas.line(
            document.leftMargin,
            0.52 * inch,
            page_width - document.rightMargin,
            0.52 * inch,
        )
        canvas.setFillColor(_MUTED)
        canvas.setFont(_FONT_REGULAR, 7.5)
        canvas.drawString(
            document.leftMargin,
            0.34 * inch,
            "LoveSync  ·  Entertainment and reflection",
        )
        canvas.drawRightString(
            document.pagesize[0] - document.rightMargin,
            0.34 * inch,
            f"Page {document.page}",
        )
        canvas.restoreState()
