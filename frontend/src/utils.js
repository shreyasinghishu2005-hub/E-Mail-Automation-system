export const CATEGORY_LABELS = {
  business_sponsorship: "Business & Sponsorship",
  hackers_unity: "Hacker's Unity",
  personal: "Personal",
  newsletter_noise: "Newsletter / Noise",
  other: "Other",
};

export const PRIORITY_LABELS = {
  urgent: "Urgent",
  high: "High",
  normal: "Normal",
  low: "Low",
};

export function formatCategory(cat) {
  return CATEGORY_LABELS[cat] || cat;
}

export function formatRelativeTime(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  const diffMs = Date.now() - date.getTime();
  const mins = Math.round(diffMs / 60000);
  if (Math.abs(mins) < 60) {
    return mins >= 0 ? `${mins}m ago` : `in ${Math.abs(mins)}m`;
  }
  const hrs = Math.round(mins / 60);
  if (Math.abs(hrs) < 48) {
    return hrs >= 0 ? `${hrs}h ago` : `in ${Math.abs(hrs)}h`;
  }
  return date.toLocaleDateString();
}
