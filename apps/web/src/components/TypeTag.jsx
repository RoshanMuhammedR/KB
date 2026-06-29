"use client";

import { styleForSource } from "@/lib/sources";

export default function TypeTag({ type }) {
  const style = styleForSource(type);
  return (
    <span className="tag">
      <span className="mono" style={{ color: style.tint }}>{style.glyph}</span>
      {style.label}
    </span>
  );
}

