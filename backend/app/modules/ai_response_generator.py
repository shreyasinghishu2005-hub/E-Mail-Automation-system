from __future__ import annotations

from dataclasses import dataclass

from app.modules.ai_providers import extract_json_object, invoke_configured_llm


DEFAULT_CATEGORY_PERSONAS: dict[str, str] = {
    "personal": (
        "Warm, authentic, concise, and helpful personal tone. Keep replies natural and conversational."
    ),
    "hackers_unity": (
        "Energetic, collaborative community-builder tone representing Hacker's Unity. "
        "Be clear about hackathon/event details, dates, next steps, and invite further coordination."
    ),
    "business_sponsorship": (
        "Executive, crisp, value-driven business tone. Acknowledge partner interest, highlight mutual ROI "
        "and sponsorship alignment, propose clear next steps or a short discovery call."
    ),
    "other": (
        "Polite, clear, professional tone that directly answers the sender's question and proposes next steps."
    ),
}

DRAFT_SYSTEM_PROMPT = """You are the AI Response Generator in a human-in-the-loop Mail Automation System.
Every reply you generate goes to a MANDATORY Manual Approval Queue before sending.
Write clear, accurate, non-fabricated responses. Never invent unverified dates, prices, or links—use [bracketed placeholders] if specific details are missing.

Return strictly valid JSON:
{
  "subject": "Re: ...",
  "body_text": "Full ready-to-review email body including greeting and sign-off",
  "tone": "2-4 word tone summary",
  "rationale": "1-2 sentences explaining how this draft addresses the sender's intent"
}
"""


@dataclass
class DraftGenerationResult:
    subject: str
    body_text: str
    ai_provider: str
    ai_model: str
    tone: str
    rationale: str


def _fallback_draft(
    *,
    sender_name: str | None,
    sender_email: str,
    subject: str,
    category: str,
    intent: str,
    ai_summary: str | None,
    instruction: str | None = None,
    custom_tone: str | None = None,
) -> DraftGenerationResult:
    recipient_first = (sender_name or sender_email.split("@")[0]).split()[0].capitalize()
    reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"

    if category == "business_sponsorship":
        body = (
            f"Hi {recipient_first},\n\n"
            f"Thank you for reaching out regarding \"{subject}\". We appreciate your interest in partnering with us.\n\n"
            f"I have reviewed your note ({ai_summary or 'partnership inquiry'}) and would love to explore how we can align "
            f"goals, audience deliverables, and sponsorship tiers. Please let me know your availability this week for a "
            f"brief 15-minute call, or share any specific deliverables/timeline you are targeting.\n\n"
            f"Best regards,\n[Your Name]\nPartnerships & Sponsorships"
        )
        tone = custom_tone or "Executive & partnership-focused"
    elif category == "hackers_unity":
        body = (
            f"Hey {recipient_first},\n\n"
            f"Thanks for connecting with Hacker's Unity about \"{subject}\"!\n\n"
            f"We're excited about this ({ai_summary or 'community collaboration'}). Could you share any preferred dates, "
            f"format details, or specific support you need from the Hacker's Unity team so we can lock in the next steps?\n\n"
            f"Cheers,\n[Your Name]\nHacker's Unity Team"
        )
        tone = custom_tone or "Warm, community-first"
    elif category == "personal":
        body = (
            f"Hi {recipient_first},\n\n"
            f"Thanks for your email about \"{subject}\"! Sounds good — let me check my schedule and get right back to "
            f"you with the exact timing.\n\n"
            f"Talk soon,\n[Your Name]"
        )
        tone = custom_tone or "Warm & conversational"
    else:
        body = (
            f"Hello {recipient_first},\n\n"
            f"Thank you for your email regarding \"{subject}\". I've reviewed your message and wanted to follow up "
            f"promptly.\n\n"
            f"[Add specific response details here]\n\n"
            f"Best regards,\n[Your Name]"
        )
        tone = custom_tone or "Clear & professional"

    if instruction:
        body += f"\n\n[Reviewer note incorporated in offline mode: {instruction}]"

    return DraftGenerationResult(
        subject=reply_subject,
        body_text=body,
        ai_provider="fallback",
        ai_model="offline-template",
        tone=tone,
        rationale=f"Structured {category} reply template prepared for manual review (intent: {intent}).",
    )


def generate_reply_draft(
    *,
    sender_name: str | None,
    sender_email: str,
    subject: str,
    body_text: str,
    category: str,
    intent: str,
    priority: str,
    ai_summary: str | None,
    personas: dict[str, str] | None = None,
    instruction: str | None = None,
    custom_tone: str | None = None,
    rule_instruction: str | None = None,
    preferred_provider: str | None = None,
    gemini_model: str | None = None,
    openai_model: str | None = None,
) -> DraftGenerationResult:
    """Generate a review-ready email reply using Gemini or OpenAI (with clean fallback)."""
    persona_map = personas or DEFAULT_CATEGORY_PERSONAS
    persona = persona_map.get(category, persona_map.get("other", DEFAULT_CATEGORY_PERSONAS["other"]))

    instructions_block = "\n".join(
        part for part in [
            f"Category Persona: {persona}",
            f"Rule Guidance: {rule_instruction}" if rule_instruction else "",
            f"Requested Tone: {custom_tone}" if custom_tone else "",
            f"Reviewer Custom Instruction: {instruction}" if instruction else "",
        ] if part
    )

    prompt = (
        f"Incoming Email Metadata:\n"
        f"- From: {sender_name or 'Unknown'} <{sender_email}>\n"
        f"- Subject: {subject}\n"
        f"- Category: {category}\n"
        f"- Intent: {intent}\n"
        f"- Priority: {priority}\n"
        f"- Summary: {ai_summary or 'N/A'}\n\n"
        f"Drafting Instructions:\n{instructions_block}\n\n"
        f"Original Email Body:\n{body_text[:4500]}"
    )

    llm_result = invoke_configured_llm(
        prompt=prompt,
        system_prompt=DRAFT_SYSTEM_PROMPT,
        preferred_provider=preferred_provider,
        gemini_model=gemini_model,
        openai_model=openai_model,
        json_mode=True,
    )
    if llm_result:
        try:
            parsed = extract_json_object(llm_result.text)
            draft_subject = str(parsed.get("subject") or (subject if subject.lower().startswith("re:") else f"Re: {subject}")).strip()
            draft_body = str(parsed.get("body_text") or "").strip()
            if draft_body:
                return DraftGenerationResult(
                    subject=draft_subject,
                    body_text=draft_body,
                    ai_provider=llm_result.provider,
                    ai_model=llm_result.model,
                    tone=str(parsed.get("tone") or custom_tone or "professional").strip(),
                    rationale=str(parsed.get("rationale") or "AI reply tailored to email context.").strip(),
                )
        except Exception:
            pass

    return _fallback_draft(
        sender_name=sender_name,
        sender_email=sender_email,
        subject=subject,
        category=category,
        intent=intent,
        ai_summary=ai_summary,
        instruction=instruction,
        custom_tone=custom_tone,
    )


def generate_followup_reminder_draft(
    *,
    sender_name: str | None,
    sender_email: str,
    subject: str,
    category: str,
    reason: str | None,
    preferred_provider: str | None = None,
    gemini_model: str | None = None,
    openai_model: str | None = None,
) -> str:
    """Generate a polite follow-up nudge text for a pending FollowUp item."""
    recipient = (sender_name or sender_email.split("@")[0]).split()[0].capitalize()
    prompt = (
        f"Write a brief, polite 3-4 sentence follow-up email body to {recipient} <{sender_email}> "
        f"regarding the thread '{subject}' (category: {category}). "
        f"Context/reason for follow-up: {reason or 'checking in on next steps'}. "
        f"Return plain email body text only."
    )
    llm_result = invoke_configured_llm(
        prompt=prompt,
        system_prompt="You write concise, polite follow-up emails for human review.",
        preferred_provider=preferred_provider,
        gemini_model=gemini_model,
        openai_model=openai_model,
        json_mode=False,
    )
    if llm_result:
        return llm_result.text

    return (
        f"Hi {recipient},\n\n"
        f"Just floating this back to the top of your inbox regarding \"{subject}\". "
        f"Let me know if you had a chance to review or if any additional details would help.\n\n"
        f"Best regards,\n[Your Name]"
    )
