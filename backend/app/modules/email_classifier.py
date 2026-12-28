from __future__ import annotations

from dataclasses import dataclass

from app.modules.ai_providers import extract_json_object, invoke_configured_llm


VALID_CATEGORIES = {
    "personal",
    "hackers_unity",
    "business_sponsorship",
    "newsletter_noise",
    "other",
}

CLASSIFIER_SYSTEM_PROMPT = """You are an Email Classifier for an all-in-one Mail Automation System covering:
1. "personal": Personal messages from friends, family, travel, banking alerts, personal appointments.
2. "hackers_unity": Emails related to Hacker's Unity (hackathons, community chapters, speakers, mentors, student partners, workshops, CTF, event logistics).
3. "business_sponsorship": Business outreach, brand sponsorships, partnership proposals, pricing tiers, invoices, contracts, commercial collaborations.
4. "newsletter_noise": Marketing newsletters, automated no-reply notifications, promos that do not require a human reply.
5. "other": Anything that does not clearly fit the above.

Return strictly valid JSON with these keys:
{
  "category": "personal|hackers_unity|business_sponsorship|newsletter_noise|other",
  "intent": "short snake_case intent label",
  "confidence": 0.0 to 1.0,
  "requires_reply": true or false,
  "ai_summary": "1-2 concise sentences summarizing the email and action needed",
  "tags": ["up to 5 lowercase tags"]
}
"""


@dataclass
class ClassificationResult:
    category: str
    intent: str
    confidence: float
    requires_reply: bool
    ai_summary: str
    tags: list[str]
    engine_used: str


def _heuristic_classify(sender_email: str, subject: str, body_text: str) -> ClassificationResult:
    sender_lower = sender_email.lower()
    text_lower = f"{subject}\n{body_text}".lower()

    if any(tok in sender_lower for tok in ("noreply", "no-reply", "donotreply", "newsletter", "notifications@")) or (
        "unsubscribe" in text_lower and any(w in text_lower for w in ("digest", "weekly", "promo", "offer", "view in browser"))
    ):
        return ClassificationResult(
            category="newsletter_noise",
            intent="automated_notification",
            confidence=0.9,
            requires_reply=False,
            ai_summary=f"Automated message or newsletter from {sender_email}: {subject}",
            tags=["automated", "no-reply"],
            engine_used="heuristic",
        )

    sponsorship_keywords = (
        "sponsor",
        "sponsorship",
        "partnership",
        "proposal",
        "pitch deck",
        "sponsorship deck",
        "tier",
        "invoice",
        "contract",
        "mou",
        "brand collaboration",
        "booth",
        "budget",
        "grant",
        "outreach",
        "commercial",
    )
    hackers_unity_keywords = (
        "hacker's unity",
        "hackers unity",
        "hackersunity",
        "hackathon",
        "workshop",
        "speaker",
        "mentor",
        "judging",
        "judge",
        "ctf",
        "community",
        "chapter",
        "devrel",
        "registration",
        "campus",
        "tech event",
    )
    personal_keywords = (
        "dinner",
        "weekend",
        "family",
        "catch up",
        "birthday",
        "trip",
        "flight",
        "appointment",
        "hey ",
        "how are you",
        "call me",
    )

    s_hits = [kw for kw in sponsorship_keywords if kw in text_lower]
    h_hits = [kw for kw in hackers_unity_keywords if kw in text_lower]
    p_hits = [kw for kw in personal_keywords if kw in text_lower]

    if s_hits and len(s_hits) >= len(h_hits):
        intent = "sponsorship_inquiry" if any(k in text_lower for k in ("sponsor", "tier", "deck")) else "business_partnership"
        tags = ["sponsorship" if "sponsor" in text_lower else "business", "outreach"]
        if any(k in text_lower for k in ("contract", "invoice", "mou")):
            tags.append("contract")
        return ClassificationResult(
            category="business_sponsorship",
            intent=intent,
            confidence=min(0.95, 0.72 + 0.05 * len(s_hits)),
            requires_reply=True,
            ai_summary=f"Business/sponsorship inquiry regarding '{subject}' from {sender_email}.",
            tags=tags[:5],
            engine_used="heuristic",
        )

    if h_hits:
        intent = "speaker_or_mentor_invite" if any(k in text_lower for k in ("speaker", "mentor", "judge")) else "community_event"
        return ClassificationResult(
            category="hackers_unity",
            intent=intent,
            confidence=min(0.94, 0.72 + 0.05 * len(h_hits)),
            requires_reply=True,
            ai_summary=f"Hacker's Unity community/event message about '{subject}'.",
            tags=["hackers-unity", intent.split("_")[0]][:5],
            engine_used="heuristic",
        )

    if p_hits or any(dom in sender_lower for dom in ("@gmail.com", "@outlook.com", "@icloud.com", "@yahoo.com")):
        return ClassificationResult(
            category="personal",
            intent="personal_correspondence",
            confidence=0.78 if p_hits else 0.68,
            requires_reply=True,
            ai_summary=f"Personal email from {sender_email} about '{subject}'.",
            tags=["personal"],
            engine_used="heuristic",
        )

    return ClassificationResult(
        category="other",
        intent="general_inquiry",
        confidence=0.62,
        requires_reply=True,
        ai_summary=f"General message from {sender_email} regarding '{subject}'.",
        tags=["general"],
        engine_used="heuristic",
    )


def classify_email(
    *,
    sender_name: str | None,
    sender_email: str,
    subject: str,
    body_text: str,
    preferred_provider: str | None = None,
    gemini_model: str | None = None,
    openai_model: str | None = None,
) -> ClassificationResult:
    """Classify incoming email using configured LLM (Gemini/OpenAI) with heuristic fallback."""
    prompt = (
        f"Sender Name: {sender_name or 'Unknown'}\n"
        f"Sender Email: {sender_email}\n"
        f"Subject: {subject}\n\n"
        f"Body:\n{body_text[:4000]}"
    )
    llm_result = invoke_configured_llm(
        prompt=prompt,
        system_prompt=CLASSIFIER_SYSTEM_PROMPT,
        preferred_provider=preferred_provider,
        gemini_model=gemini_model,
        openai_model=openai_model,
        json_mode=True,
    )
    if llm_result:
        try:
            parsed = extract_json_object(llm_result.text)
            category = str(parsed.get("category", "other")).strip().lower()
            if category not in VALID_CATEGORIES:
                category = "other"
            confidence = max(0.0, min(1.0, float(parsed.get("confidence", 0.8))))
            tags = [str(t).strip().lower() for t in (parsed.get("tags") or []) if str(t).strip()][:5]
            return ClassificationResult(
                category=category,
                intent=str(parsed.get("intent", "general_inquiry")).strip().lower().replace(" ", "_")[:100],
                confidence=round(confidence, 2),
                requires_reply=bool(parsed.get("requires_reply", category != "newsletter_noise")),
                ai_summary=str(parsed.get("ai_summary") or subject).strip(),
                tags=tags,
                engine_used=f"{llm_result.provider}:{llm_result.model}",
            )
        except Exception:
            pass

    return _heuristic_classify(sender_email=sender_email, subject=subject, body_text=body_text)
