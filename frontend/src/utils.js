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

const AVATAR_TONES = [
  { bg: "#e3ebf8", fg: "#284b8c" },
  { bg: "#e2f0e8", fg: "#215c3b" },
  { bg: "#f4ead9", fg: "#7c4e18" },
  { bg: "#ebe7f4", fg: "#4b387c" },
  { bg: "#e6eaef", fg: "#334155" },
];

export function formatCategory(cat) {
  return CATEGORY_LABELS[cat] || cat;
}

export function getInitials(name, email) {
  const source = (name || email || "?").trim();
  const parts = source.split(/[\s.@_]+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export function getAvatarStyle(seed) {
  const str = seed || "mail";
  let hash = 0;
  for (let i = 0; i < str.length; i += 1) {
    hash = (hash * 31 + str.charCodeAt(i)) >>> 0;
  }
  const tone = AVATAR_TONES[hash % AVATAR_TONES.length];
  return { backgroundColor: tone.bg, color: tone.fg };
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
