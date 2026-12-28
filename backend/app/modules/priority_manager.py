from __future__ import annotations

from dataclasses import dataclass


PRIORITY_RANK = {"low": 1, "normal": 2, "high": 3, "urgent": 4}


@dataclass
class PriorityResult:
    priority: str
    priority_score: int
    priority_reasons: list[str]


def score_priority(
    *,
    sender_email: str,
    subject: str,
    body_text: str,
    category: str,
    requires_reply: bool,
    vip_senders: list[str] | None = None,
    rule_target_priority: str | None = None,
) -> PriorityResult:
    """Compute urgency level, numeric score (0-100), and human-readable reasons."""
    if not requires_reply or category == "newsletter_noise":
        return PriorityResult(
            priority="low",
            priority_score=15,
            priority_reasons=["Automated or non-reply message"],
        )

    score = 45
    reasons: list[str] = []
    text_lower = f"{subject}\n{body_text}".lower()
    sender_lower = sender_email.lower()

    if category == "business_sponsorship":
        score += 18
        reasons.append("Business / sponsorship opportunity")
    elif category == "hackers_unity":
        score += 12
        reasons.append("Hacker's Unity community / event thread")
    elif category == "personal":
        score += 5

    urgent_markers = (
        "urgent",
        "asap",
        "immediately",
        "today",
        "tonight",
        "tomorrow",
        "deadline",
        "final reminder",
        "last day",
        "time-sensitive",
        "action required",
        "blocked",
    )
    matched_urgent = [kw for kw in urgent_markers if kw in text_lower]
    if matched_urgent:
        score += min(30, 15 + 5 * len(matched_urgent))
        reasons.append(f"Urgent keywords detected: {', '.join(matched_urgent[:3])}")

    high_value_markers = (
        "sponsorship",
        "contract",
        "mou",
        "invoice",
        "payment",
        "$",
        "usd",
        "inr",
        "speaker",
        "keynote",
        "partnership",
        "confirm",
    )
    matched_value = [kw for kw in high_value_markers if kw in text_lower]
    if matched_value:
        score += min(20, 8 + 4 * len(matched_value))
        reasons.append(f"High-impact terms: {', '.join(matched_value[:3])}")

    if vip_senders:
        for vip in vip_senders:
            v = vip.strip().lower()
            if v and (v in sender_lower):
                score += 20
                reasons.append(f"VIP sender/domain match ({vip})")
                break

    score = max(0, min(100, score))

    if score >= 80:
        priority = "urgent"
    elif score >= 62:
        priority = "high"
    elif score >= 35:
        priority = "normal"
    else:
        priority = "low"

    if rule_target_priority in PRIORITY_RANK and PRIORITY_RANK[rule_target_priority] > PRIORITY_RANK[priority]:
        priority = rule_target_priority
        score = max(score, 82 if priority == "urgent" else 68)
        reasons.append(f"Escalated to {priority} by automation rule")

    if not reasons:
        reasons.append("Standard inbound correspondence")

    return PriorityResult(priority=priority, priority_score=score, priority_reasons=reasons)
