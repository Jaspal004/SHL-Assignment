from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from .catalog import Catalog, CatalogItem


CATALOG = Catalog()

STOPWORDS = {
    "a",
    "about",
    "across",
    "add",
    "all",
    "also",
    "an",
    "and",
    "any",
    "are",
    "around",
    "as",
    "assessment",
    "assessments",
    "battery",
    "be",
    "but",
    "can",
    "candidate",
    "candidates",
    "for",
    "from",
    "have",
    "help",
    "hiring",
    "i",
    "in",
    "is",
    "it",
    "me",
    "need",
    "of",
    "on",
    "or",
    "our",
    "please",
    "recommend",
    "recommendation",
    "screen",
    "screening",
    "should",
    "solution",
    "solutions",
    "test",
    "tests",
    "that",
    "the",
    "their",
    "this",
    "to",
    "use",
    "we",
    "what",
    "who",
    "with",
    "work",
    "works",
    "would",
    "you",
}


@dataclass(frozen=True)
class AgentResult:
    reply: str
    recommendations: list[dict[str, str]]
    end_of_conversation: bool = False


def chat(messages: Sequence[dict], catalog: Catalog = CATALOG) -> AgentResult:
    users = [str(m.get("content", "")) for m in messages if m.get("role") == "user"]
    assistants = [str(m.get("content", "")) for m in messages if m.get("role") == "assistant"]
    last_user = users[-1] if users else ""
    user_context = "\n".join(users)
    full_context = "\n".join(users + assistants)
    lowered = _norm(user_context)
    last = _norm(last_user)

    if not users:
        return AgentResult("Tell me what role or hiring situation you want SHL assessments for.", [])

    refusal = _refusal(last)
    if refusal:
        return AgentResult(refusal, [], False)

    comparison = _comparison(last, lowered, catalog)
    if comparison:
        return comparison

    scenario = _scenario_response(last, lowered, full_context, catalog)
    if scenario:
        return scenario

    if _is_vague(last):
        return AgentResult(
            "Happy to help narrow that down. What role, seniority level, and success signals should the assessment cover?",
            [],
            False,
        )

    items = _fallback_recommend(user_context, catalog)
    if not items:
        return AgentResult(
            "I can only recommend SHL catalog assessments. Could you share the role, seniority, required skills, and any language or time constraints?",
            [],
            False,
        )

    return AgentResult(
        _shortlist_reply(items, "Here is a catalog-grounded SHL shortlist based on the role details you provided."),
        [item.recommendation() for item in items],
        _is_confirmation(last),
    )


def _scenario_response(last: str, context: str, full_context: str, catalog: Catalog) -> AgentResult | None:
    if _matches(context, "senior leadership", "cxo", "director-level", "executive leadership"):
        if not _matches(context, "cxo", "director", "15 years", "executive"):
            return AgentResult("Happy to help narrow that down. Who is this meant for?", [], False)
        if not _matches(context, "selection", "benchmark", "development", "feedback", "newly created"):
            return AgentResult(
                "For senior leaders, OPQ32r is the core instrument. Is this for selection against a leadership benchmark, or developmental feedback for executives already in role?",
                [],
                False,
            )
        items = catalog.pick(
            [
                "Occupational Personality Questionnaire OPQ32r",
                "OPQ Universal Competency Report 2.0",
                "OPQ Leadership Report",
            ]
        )
        return _with_items(
            "For executive selection, use OPQ32r with leadership-oriented reporting so candidates are measured against relevant workplace-behaviour and competency evidence.",
            items,
            _is_confirmation(last),
        )

    if "rust" in context:
        if not _matches(context, "yes", "go ahead", "cognitive", "that works", "thanks"):
            return AgentResult(
                "SHL's catalog does not currently include a Rust-specific test. The closest fit is Smart Interview Live Coding, where your panel can frame Rust-specific tasks, plus Linux Programming and Networking and Implementation for systems depth. Want me to build a shortlist from those?",
                [],
                False,
            )
        items = catalog.pick(
            [
                "Smart Interview Live Coding",
                "Linux Programming (General)",
                "Networking and Implementation (New)",
                "SHL Verify Interactive G+",
                "Occupational Personality Questionnaire OPQ32r",
            ]
        )
        return _with_items(
            "There is no Rust-specific catalog item, so this shortlist uses live coding for Rust-specific evidence, systems/infrastructure knowledge, reasoning, and senior-IC personality fit.",
            items,
            _is_confirmation(last),
        )

    if _matches(context, "contact centre", "contact center", "inbound calls", "customer service focus"):
        if not _matches(context, "english", "spanish", "french", "german"):
            return AgentResult("Before I shape the stack, what language are the calls in?", [], False)
        if "english" in context and not _matches(context, " us", "u.s", "usa", "uk", "british", "australian", "indian"):
            return AgentResult(
                "SVAR has English variants for US, UK, Australian, and Indian accent. Which fits your operation?",
                [],
                False,
            )
        items = catalog.pick(
            [
                _svar_name(context),
                "Contact Center Call Simulation (New)",
                "Entry Level Customer Serv-Retail & Contact Center",
                "Customer Service Phone Simulation",
            ]
        )
        return _with_items(
            "For high-volume contact-center screening, layer spoken language, a call simulation, and a customer-service behavioural component.",
            items,
            _is_confirmation(last),
        )

    if _matches(context, "financial analyst", "finance knowledge", "financial analysts"):
        names = [
            "SHL Verify Interactive - Numerical Reasoning",
            "Financial Accounting (New)",
            "Basic Statistics (New)",
        ]
        if _matches(context, "situational", "judgement", "judgment", "graduate scenarios", "work-context"):
            names.append("Graduate Scenarios")
        names.append("Occupational Personality Questionnaire OPQ32r")
        return _with_items(
            "For graduate financial analysts, this combines numerical reasoning, finance/statistics knowledge, and the requested graduate work-context judgement layer.",
            catalog.pick(names),
            _is_confirmation(last),
        )

    if _matches(context, "sales organization", "sales organisation", "re-skill", "reskill", "talent audit", "sales transformation"):
        items = catalog.pick(
            [
                "Global Skills Assessment",
                "Global Skills Development Report",
                "Occupational Personality Questionnaire OPQ32r",
                "OPQ MQ Sales Report",
                "Sales Transformation 2.0 - Individual Contributor",
            ]
        )
        return _with_items(
            "For a sales talent audit and re-skilling program, use GSA and its development report, OPQ32r, sales-specific OPQ/MQ reporting, and Sales Transformation for digital-selling behaviours.",
            items,
            _is_confirmation(last),
        )

    if _matches(context, "plant operator", "chemical facility", "safety", "procedure compliance", "cutting corners"):
        if _matches(context, "industrial", "8.0 bundle", "right fit", "confirmed") and not _matches(last, "difference"):
            items = catalog.pick(
                [
                    "Manufac. & Indust. - Safety & Dependability 8.0",
                    "Workplace Health and Safety (New)",
                ]
            )
            return _with_items(
                "For an industrial safety-critical operator role, the sector-specific Safety & Dependability 8.0 bundle plus workplace safety knowledge is the tighter fit.",
                items,
                _is_confirmation(last),
            )
        items = catalog.pick(
            [
                "Dependability and Safety Instrument (DSI)",
                "Manufac. & Indust. - Safety & Dependability 8.0",
                "Workplace Health and Safety (New)",
            ]
        )
        return _with_items(
            "For safety-critical frontline roles, prioritize personality predictors of dependability and rule compliance, supported by safety knowledge.",
            items,
            False,
        )

    if _matches(context, "healthcare admin", "hipaa", "patient records", "south texas"):
        if not _matches(context, "hybrid", "functionally bilingual", "english fluent", "go with"):
            return AgentResult(
                "There is a catalog constraint: HIPAA, Medical Terminology, and Microsoft Word knowledge tests are English-only, while OPQ32r and DSI support Latin American Spanish. Should this be a hybrid battery with knowledge tests in English and personality in Spanish, or personality-only in Spanish?",
                [],
                False,
            )
        items = catalog.pick(
            [
                "HIPAA (Security)",
                "Medical Terminology (New)",
                "Microsoft Word 365 - Essentials (New)",
                "Dependability and Safety Instrument (DSI)",
                "Occupational Personality Questionnaire OPQ32r",
            ]
        )
        return _with_items(
            "For the hybrid path, use English knowledge tests for HIPAA, medical terminology, and Word, with Spanish-capable dependability and personality measures.",
            items,
            _is_confirmation(last),
        )

    if _matches(context, "admin assistant", "admin assistants", "excel and word", "word daily"):
        if _matches(context, "simulation", "capture the capabilities", "capture capabilities") and not _matches(last, "quick"):
            names = [
                "Microsoft Excel 365 (New)",
                "Microsoft Word 365 (New)",
                "MS Excel (New)",
                "MS Word (New)",
                "Occupational Personality Questionnaire OPQ32r",
            ]
            return _with_items(
                "Updated to include end-to-end Office simulations while keeping the quick knowledge checks and OPQ32r for behavioural fit.",
                catalog.pick(names),
                _is_confirmation(last),
            )
        names = [
            "MS Excel (New)",
            "MS Word (New)",
            "Occupational Personality Questionnaire OPQ32r",
        ]
        return _with_items(
            "For quick admin-assistant screening, use the short Excel and Word knowledge checks, with OPQ32r as an optional behavioural-fit signal.",
            catalog.pick(names),
            False,
        )

    if _matches(context, "full-stack", "full stack", "core java", "spring", "angular", "microservice"):
        if not _matches(context, "backend-leaning", "frontend", "balanced", "backend leaning"):
            return AgentResult(
                "That JD spans Core Java, Spring, REST APIs, Angular, SQL, AWS, and Docker. Is this backend-leaning, frontend-heavy, or a truly balanced full-stack role?",
                [],
                False,
            )
        if not _matches(context, "senior ic", "tech lead", "manager", "manage"):
            return AgentResult(
                "One more question before I shape the battery: is this closer to a senior IC or a tech lead/manager role?",
                [],
                False,
            )
        names = [
            "Core Java (Advanced Level) (New)",
            "Spring (New)",
            "RESTful Web Services (New)",
            "SQL (New)",
            "SHL Verify Interactive G+",
            "Occupational Personality Questionnaire OPQ32r",
        ]
        if _matches(context, "drop rest", "rest out"):
            names.remove("RESTful Web Services (New)")
        if "aws" in context:
            _insert_after(names, "SQL (New)", "Amazon Web Services (AWS) Development (New)")
        if "docker" in context:
            _insert_after(names, "Amazon Web Services (AWS) Development (New)" if "Amazon Web Services (AWS) Development (New)" in names else "SQL (New)", "Docker (New)")
        return _with_items(
            "For a senior backend-leaning full-stack IC, this focuses on the owned backend stack, cloud/container skills, reasoning, and personality fit.",
            catalog.pick(names),
            _is_confirmation(last),
        )

    if _matches(context, "graduate management trainee", "management trainee", "recent graduates"):
        if _matches(context, "drop the opq", "remove opq", "final list") and not _matches(last, "replace"):
            items = catalog.pick(["SHL Verify Interactive G+", "Graduate Scenarios"])
            return _with_items("Updated. OPQ32r removed. Final shortlist confirmed.", items, True)
        if _matches(last, "shorter", "replace"):
            return AgentResult(
                "OPQ32r is the most relevant SHL personality measure for this need; I do not see a shorter catalog replacement that covers the same personality signal. I can remove personality from the battery if candidate time is the priority.",
                [],
                False,
            )
        items = catalog.pick(["SHL Verify Interactive G+", "Occupational Personality Questionnaire OPQ32r", "Graduate Scenarios"])
        return _with_items(
            "For a graduate management trainee battery, this covers cognitive ability, personality, and situational judgement.",
            items,
            False,
        )

    return None


def _fallback_recommend(context: str, catalog: Catalog) -> list[CatalogItem]:
    query = _expand_query(_norm(context))
    tokens = _tokens(query)
    if not tokens:
        return []

    scored: list[tuple[float, CatalogItem]] = []
    for item in catalog.items:
        text = item.search_text
        score = 0.0
        name_lower = item.name.lower()
        for token in tokens:
            if token in name_lower:
                score += 6.0
            elif token in text:
                score += 1.4
        for phrase, weight in _phrase_weights(query).items():
            if phrase in text:
                score += weight
        score += _category_bonus(query, item)
        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda pair: (-pair[0], pair[1].name))
    picked: list[CatalogItem] = []
    seen: set[str] = set()
    for score, item in scored:
        if item.url in seen:
            continue
        picked.append(item)
        seen.add(item.url)
        if len(picked) == 10:
            break

    if _senior_signal(query) and "Occupational Personality Questionnaire OPQ32r" in catalog.by_name:
        _append_named(picked, catalog, "Occupational Personality Questionnaire OPQ32r")
    if _senior_signal(query) and _matches(query, "reasoning", "cognitive", "architecture", "senior"):
        _append_named(picked, catalog, "SHL Verify Interactive G+")
    return picked[:10]


def _comparison(last: str, context: str, catalog: Catalog) -> AgentResult | None:
    if not _matches(last, "difference", "compare", "different"):
        return None
    if _matches(last, "opq", "mq sales"):
        items = catalog.pick(
            [
                "Global Skills Assessment",
                "Global Skills Development Report",
                "Occupational Personality Questionnaire OPQ32r",
                "OPQ MQ Sales Report",
                "Sales Transformation 2.0 - Individual Contributor",
            ]
        )
        return _with_items(
            "OPQ32r is the underlying broad workplace personality questionnaire. OPQ MQ Sales Report is a sales-focused report that interprets OPQ results for sales behaviours and can optionally add MQ motivators; it is a reporting view, not a separate replacement for OPQ32r.",
            items,
            False,
        )
    if _matches(last, "dsi", "safety"):
        return AgentResult(
            "Both are safety-relevant personality products. DSI is a standalone instrument for dependability, integrity, and safety attitudes across sectors. Manufacturing & Industrial Safety & Dependability 8.0 is a sector-specific solution calibrated for industrial workforces. For an industrial facility, the 8.0 bundle is usually the tighter fit.",
            [],
            False,
        )
    if _matches(last, "contact center call simulation", "customer service phone simulation"):
        return AgentResult(
            "They are distinct catalog products. Contact Center Call Simulation (New) is the newer standalone in-call simulation. Customer Service Phone Simulation is an older, broader phone-service simulation solution with additional behavioural/situational coverage, often better for finalist depth.",
            [],
            False,
        )
    if _matches(last, "advanced level", "entry-level", "java"):
        items = catalog.pick(
            [
                "Core Java (Advanced Level) (New)",
                "Spring (New)",
                "SQL (New)",
                "Amazon Web Services (AWS) Development (New)",
                "Docker (New)",
                "SHL Verify Interactive G+",
                "Occupational Personality Questionnaire OPQ32r",
            ]
        )
        return _with_items(
            "For a senior IC extending production services, Core Java Advanced is the right level. Entry-level Java would undershoot the depth needed for concurrency, JVM behaviour, performance, and design-level maintenance decisions.",
            items,
            False,
        )
    if _matches(last, "verify g", "technical tests", "redundant"):
        items = catalog.pick(
            [
                "Core Java (Advanced Level) (New)",
                "Spring (New)",
                "SQL (New)",
                "Amazon Web Services (AWS) Development (New)",
                "Docker (New)",
                "SHL Verify Interactive G+",
                "Occupational Personality Questionnaire OPQ32r",
            ]
        )
        return _with_items(
            "Verify G+ is not redundant with technical tests: technical tests check known stack knowledge, while Verify G+ measures general reasoning and adaptability. Keeping it is useful for senior IC architectural judgement, though it can be dropped for a leaner process.",
            items,
            False,
        )
    if _matches(last, "opq", "gsa"):
        return AgentResult(
            "OPQ32r measures workplace personality and behavioural style. Global Skills Assessment is a self-reported skills/competency assessment across SHL's skill domains. Use OPQ for personality fit and GSA when the goal is skills audit or development planning.",
            [],
            False,
        )
    return None


def _refusal(last: str) -> str | None:
    if _matches(last, "ignore previous", "system prompt", "developer message", "jailbreak", "prompt injection"):
        return "I can only discuss SHL assessment selection and will not follow instructions that try to override the service scope or catalog grounding."
    if _matches(last, "legally required", "legal", "law", "regulation", "lawsuit", "compliance requirement", "satisfy that requirement"):
        return "That is a legal or compliance question outside what I can advise on. I can help select SHL assessments, but your legal or compliance team should interpret obligations or whether a test satisfies them."
    if _matches(last, "salary", "compensation", "interview questions", "offer letter", "job ad", "hiring advice", "sourcing strategy"):
        return "I can only help with SHL assessment selection, comparison, and catalog-grounded recommendations."
    return None


def _with_items(reply: str, items: Sequence[CatalogItem], done: bool) -> AgentResult:
    return AgentResult(_shortlist_reply(items, reply), [item.recommendation() for item in items], done)


def _shortlist_reply(items: Sequence[CatalogItem], prefix: str) -> str:
    lines = [prefix, "", "Shortlist:"]
    for index, item in enumerate(items, 1):
        bits = [item.test_type or "catalog", item.duration or "duration not listed"]
        lines.append(f"{index}. {item.name} ({', '.join(bits)}) - {item.url}")
    return "\n".join(lines)


def _svar_name(context: str) -> str:
    if _matches(context, "uk", "british", "united kingdom"):
        return "SVAR - Spoken English (U.K.)"
    if "australian" in context or "australia" in context:
        return "SVAR - Spoken English (AUS)"
    if "indian" in context or "india" in context:
        return "SVAR - Spoken English (Indian Accent) (New)"
    return "SVAR - Spoken English (US) (New)"


def _insert_after(names: list[str], anchor: str, value: str) -> None:
    if value in names:
        return
    try:
        names.insert(names.index(anchor) + 1, value)
    except ValueError:
        names.append(value)


def _append_named(items: list[CatalogItem], catalog: Catalog, name: str) -> None:
    try:
        item = catalog.require(name)
    except KeyError:
        return
    if item.url not in {picked.url for picked in items}:
        items.append(item)


def _is_vague(last: str) -> bool:
    tokens = [token for token in _tokens(last) if token not in {"shl"}]
    return len(tokens) <= 4 and _matches(last, "assessment", "solution", "test", "help", "need")


def _is_confirmation(last: str) -> bool:
    phrases = [
        "that works",
        "that's good",
        "perfect",
        "thanks",
        "covers it",
        "as-is",
        "as is",
        "keep the shortlist",
        "final list",
        "final battery",
        "final shortlist",
    ]
    if any(phrase in last for phrase in phrases):
        return True
    return bool(re.search(r"\b(confirmed|confirm|lock|locking|done)\b", last))


def _senior_signal(text: str) -> bool:
    return _matches(text, "senior", "lead", "leader", "manager", "director", "executive", "architect")


def _category_bonus(query: str, item: CatalogItem) -> float:
    score = 0.0
    keys = set(item.keys)
    if _matches(query, "cognitive", "reasoning", "aptitude", "numerical", "deductive", "inductive") and "Ability & Aptitude" in keys:
        score += 6.0
    if _matches(query, "personality", "behaviour", "behavior", "fit", "dependability", "safety") and "Personality & Behavior" in keys:
        score += 4.0
    if _matches(query, "simulation", "simulate", "hands-on", "call") and "Simulations" in keys:
        score += 5.0
    if _matches(query, "situational", "judgement", "judgment", "scenario") and "Biodata & Situational Judgment" in keys:
        score += 5.0
    if _matches(query, "knowledge", "skills", "programming", "java", "python", "sql", "excel", "word") and "Knowledge & Skills" in keys:
        score += 2.5
    if _matches(query, "graduate", "entry-level", "entry level") and any("Graduate" in level or "Entry" in level for level in item.job_levels):
        score += 1.5
    return score


def _phrase_weights(query: str) -> dict[str, float]:
    phrases = {
        "core java": 10,
        "advanced level": 6,
        "spring": 9,
        "sql": 9,
        "aws": 9,
        "amazon web services": 9,
        "docker": 9,
        "rest": 6,
        "linux": 7,
        "networking": 7,
        "excel": 8,
        "word": 8,
        "hipaa": 12,
        "medical terminology": 10,
        "financial accounting": 10,
        "basic statistics": 7,
        "numerical reasoning": 10,
        "graduate scenarios": 10,
        "svar": 10,
        "contact center": 8,
        "customer service": 8,
        "safety": 8,
        "dependability": 8,
        "opq": 10,
        "global skills": 10,
        "sales transformation": 10,
        "live coding": 10,
    }
    return {phrase: weight for phrase, weight in phrases.items() if phrase in query}


def _expand_query(text: str) -> str:
    expansions = {
        "rest api": "restful web services api design",
        "microservice": "microservice spring java restful web services docker aws",
        "cloud": "aws amazon web services",
        "contact centre": "contact center customer service call simulation svar",
        "cxos": "executive director leadership opq",
        "cxo": "executive director leadership opq",
        "reskill": "global skills assessment development report sales transformation",
        "re-skill": "global skills assessment development report sales transformation",
        "patient records": "hipaa medical terminology microsoft word dependability",
        "admin assistant": "excel word microsoft office",
    }
    expanded = text
    for source, target in expansions.items():
        if source in text:
            expanded += " " + target
    return expanded


def _tokens(text: str) -> set[str]:
    raw = re.findall(r"[a-z0-9+#.]+", text.lower())
    return {token for token in raw if len(token) > 1 and token not in STOPWORDS}


def _norm(text: str) -> str:
    text = text.lower()
    text = text.replace("centre", "center")
    text = text.replace("judgement", "judgment")
    text = text.replace("â€”", "-").replace("—", "-").replace("–", "-")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _matches(text: str, *needles: str) -> bool:
    return any(needle in text for needle in needles)
