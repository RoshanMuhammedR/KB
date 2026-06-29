export const SOURCE_STYLE = {
  youtube: { label: "YouTube", glyph: "▶", tint: "#C24B4B" },
  github: { label: "GitHub", glyph: "⌂", tint: "#3F4A3F" },
  pdf: { label: "PDF", glyph: "¶", tint: "#A85332" },
  local_file: { label: "Text", glyph: "❑", tint: "#73736D" },
  website: { label: "Web", glyph: "◐", tint: "#5B7C99" },
  notion: { label: "Notion", glyph: "◇", tint: "#6B6258" },
  google_docs: { label: "Docs", glyph: "≡", tint: "#7A8B5C" },
  audio: { label: "Audio", glyph: "∿", tint: "#8A5A4A" },
};

export function styleForSource(id) {
  return SOURCE_STYLE[id] || { label: id || "Source", glyph: "•", tint: "#73736D" };
}

export function detectUrlSource(url) {
  const value = (url || "").trim().toLowerCase();
  if (!value) return null;
  if (value.includes("youtube.com") || value.includes("youtu.be")) return "youtube";
  if (value.includes("github.com")) return "github";
  if (/^https?:\/\//.test(value)) return "website";
  return null;
}

