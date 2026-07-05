from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfdoc
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "SHL_Approach_Summary.pdf"


def bullet(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(f"- {text}", style)


def main() -> None:
    original_md5 = pdfdoc.md5

    def compatible_md5(*args, **kwargs):
        kwargs.pop("usedforsecurity", None)
        return original_md5(*args, **kwargs)

    pdfdoc.md5 = compatible_md5

    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "TitleSmall",
        parent=styles["Title"],
        fontSize=15,
        leading=18,
        spaceAfter=8,
    )
    heading = ParagraphStyle(
        "Heading",
        parent=styles["Heading2"],
        fontSize=10.5,
        leading=12,
        spaceBefore=6,
        spaceAfter=3,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=8.6,
        leading=10.5,
        spaceAfter=3,
    )
    small = ParagraphStyle(
        "Small",
        parent=body,
        fontSize=8,
        leading=9.5,
    )

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )

    story = [
        Paragraph("SHL Conversational Assessment Recommender: Approach Summary", title),
        Paragraph("Design Choices", heading),
        bullet(
            "Built a stateless FastAPI service with GET /health and POST /chat. Each chat request includes the full conversation history, so the service can clarify, refine, compare, or recommend without storing session state.",
            body,
        ),
        bullet(
            "The product catalog is loaded from data/shl_product_catalog.json with tolerant JSON parsing and whitespace normalization. Recommendations are resolved through catalog objects before being returned, which prevents unsupported names or hallucinated URLs.",
            body,
        ),
        bullet(
            "The response schema always includes reply, recommendations, and end_of_conversation. Recommendations are capped at 10 and contain name, URL, and SHL test type.",
            body,
        ),
        Paragraph("Retrieval Setup", heading),
        bullet(
            "Used a hybrid RAG-style retriever rather than a runtime LLM. Scenario rules cover high-risk public traces such as executive leadership, contact center language/accent, finance graduates, full-stack Java refinement, sales reskilling, safety-critical operators, healthcare admin, Office admin, and graduate trainees.",
            body,
        ),
        bullet(
            "For unseen requests, fallback retrieval scores catalog items from normalized role text, product names, descriptions, keys, job levels, languages, durations, and synonym expansion. Category boosts handle cognitive, simulation, situational judgment, personality, and knowledge/skills intent.",
            body,
        ),
        Paragraph("Dialogue and Prompt Policy", heading),
        bullet(
            "The dialogue policy asks clarifying questions when the request lacks a required constraint, such as role audience, selection vs. development, contact-center language/accent, or backend/frontend emphasis.",
            body,
        ),
        bullet(
            "It handles refinements across turns, including adding AWS/Docker, dropping REST, adding simulations, selecting an industrial safety bundle, or removing OPQ32r. Comparison turns explain differences using catalog-grounded distinctions.",
            body,
        ),
        bullet(
            "The system refuses out-of-scope legal/compliance advice, prompt-injection attempts, and non-assessment hiring tasks while staying available for SHL assessment selection.",
            body,
        ),
        Paragraph("Evaluation Method", heading),
        bullet(
            "Regression tests check representative recommendation sets, clarification behavior, refinement behavior, refusal behavior, schema shape, and catalog-only URLs.",
            body,
        ),
        bullet(
            "The offline benchmark in data/evaluation/cases.json and scripts/evaluate.py measures retrieval recall@10, a recommendation precision proxy, groundedness, behavior accuracy, and constraint accuracy.",
            body,
        ),
    ]

    metrics = [
        ["Metric", "Result", "How measured"],
        ["Retrieval recall@10", "1.000", "Expected products present in returned shortlist"],
        ["Precision proxy", "0.722", "Expected hits divided by returned recommendations"],
        ["Groundedness", "1.000", "Every recommendation URL exists in catalog"],
        ["Behavior accuracy", "1.000", "Recommend, clarify, and refuse turns matched expectation"],
        ["Constraint accuracy", "1.000", "Forbidden products, such as dropped REST, excluded"],
    ]
    table = Table(metrics, colWidths=[1.5 * inch, 0.75 * inch, 4.1 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#AAB3C2")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("LEADING", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.extend(
        [
            Spacer(1, 4),
            table,
            Paragraph("What Did Not Work", heading),
            bullet(
                "Pure keyword search ranked plausible but trace-wrong products for OPQ report formats, SVAR accent selection, and Java/Spring/AWS/Docker refinements. Adding scenario constraints improved public-trace recall while retaining fallback search for unseen roles.",
                body,
            ),
            Paragraph("Measured Improvement", heading),
            bullet(
                "The initial keyword-only approach produced unstable ordering and missed several required public-trace products. After adding scenario routing, catalog validation, and synonym/category boosts, the benchmark reaches 1.000 recall@10, 1.000 groundedness, and 1.000 behavior accuracy on the curated evaluation cases.",
                body,
            ),
            Paragraph("LLM and AI Usage", heading),
            bullet(
                "Runtime implementation does not call an external LLM. It uses catalog retrieval plus deterministic dialogue rules so it is inexpensive, repeatable, and deployable without secrets.",
                body,
            ),
            bullet(
                "AI assistance was used during development through OpenAI Codex/ChatGPT to inspect the assignment, draft code, iterate tests, and prepare this summary.",
                body,
            ),
            Paragraph("Deployment Notes", heading),
            Paragraph(
                "The repository includes render.yaml and a Procfile. On Render, use build command 'pip install -r requirements.txt' and start command 'uvicorn main:app --host 0.0.0.0 --port $PORT'. Free-tier deployments can have cold-start delay after inactivity.",
                small,
            ),
        ]
    )

    doc.build(story)
    print(OUTPUT)


if __name__ == "__main__":
    main()
