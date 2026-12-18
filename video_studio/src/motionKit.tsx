import React from "react";
import { interpolate, Easing } from "remotion";

export const ARABIC_FONT = "'Noto Sans Arabic', 'Cairo', 'DejaVu Sans', sans-serif";
export const LATIN_FONT = "'Inter', 'DejaVu Sans', sans-serif";

export interface DynamicPalette {
  bg: string;
  bgFlat: string;
  cardBg: string;
  cardBorder: string;
  subBg: string;
  text: string;
  muted: string;
  accent: string;
  accent2: string;
  accentSoft: string;
  isDark: boolean;
}

export const DEFAULT_PALETTE: DynamicPalette = {
  bg: "radial-gradient(circle at 76% 18%, #1e293b 0%, #0f172a 55%, #070b14 100%)",
  bgFlat: "#070b14",
  cardBg: "rgba(15, 23, 42, 0.88)",
  cardBorder: "rgba(148, 163, 184, 0.22)",
  subBg: "rgba(30, 41, 59, 0.78)",
  text: "#f8fafc",
  muted: "#94a3b8",
  accent: "#38bdf8",
  accent2: "#a78bfa",
  accentSoft: "rgba(56, 189, 248, 0.16)",
  isDark: true,
};

export const anim = (
  frame: number,
  start: number,
  end: number,
  mode: "out" | "inOut" | "linear" = "out"
): number => {
  if (end <= start) return frame >= end ? 1 : 0;
  const easing =
    mode === "inOut"
      ? Easing.inOut(Easing.cubic)
      : mode === "linear"
        ? Easing.linear
        : Easing.out(Easing.cubic);
  return interpolate(frame, [start, end], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing,
  });
};

export const range = (t: number, outMin: number, outMax: number): number => {
  const clamped = Math.max(0, Math.min(1, t));
  return outMin + (outMax - outMin) * clamped;
};

export const cleanText = (text: string) =>
  String(text || "")
    .replace(/^[\s•\-\*–—\d\.\)\:]+/, "")
    .replace(/\bالـ\s*([A-Za-z0-9])/g, "$1")
    .trim();

export const MixedText: React.FC<{ text: string; accentLatin?: string }> = ({
  text,
  accentLatin,
}) => {
  const cleaned = String(text || "").replace(/\bالـ\s*([A-Za-z0-9])/g, "$1");
  const parts = cleaned.split(
    /([A-Za-z0-9][A-Za-z0-9\+\#\.\-_\/:% ]*[A-Za-z0-9]|[A-Za-z0-9])/g
  );
  return (
    <>
      {parts.map((part, idx) => {
        if (!part) return null;
        if (/^[A-Za-z0-9]/.test(part)) {
          return (
            <span
              key={idx}
              dir="ltr"
              style={{
                display: "inline-block",
                unicodeBidi: "isolate",
                fontFamily: LATIN_FONT,
                fontSize: "0.9em",
                fontWeight: 800,
                letterSpacing: "-0.01em",
                margin: "0 4px",
                color: accentLatin || "inherit",
              }}
            >
              {part.trim()}
            </span>
          );
        }
        return <React.Fragment key={idx}>{part}</React.Fragment>;
      })}
    </>
  );
};

export const RadialGauge: React.FC<{
  progress: number;
  valueLabel: string;
  caption?: string;
  color: string;
  trackColor?: string;
  textColor?: string;
  size?: number;
}> = ({
  progress,
  valueLabel,
  caption,
  color,
  trackColor = "rgba(148,163,184,0.22)",
  textColor = "#f8fafc",
  size = 210,
}) => {
  const p = Math.max(0, Math.min(1, progress));
  const r = 42;
  const circ = 2 * Math.PI * r;
  const trimmed = (valueLabel || "").trim();
  const len = trimmed.length;
  const valScale = len <= 4 ? 0.205 : len <= 6 ? 0.16 : len <= 8 ? 0.128 : 0.105;
  const valFontSize = Math.round(size * valScale);
  const capFontSize = Math.max(15, Math.round(size * 0.082));
  const isLatin = /^[A-Za-z0-9\+\-%.$]+$/.test(trimmed);

  return (
    <div style={{ position: "relative", width: size, height: size, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <svg width={size} height={size} viewBox="0 0 100 100" style={{ transform: "rotate(-90deg)" }}>
        <circle cx="50" cy="50" r={r} fill="none" stroke={trackColor} strokeWidth="9" />
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={circ * (1 - p)}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          padding: `0 ${Math.round(size * 0.15)}px`,
          textAlign: "center",
          gap: 4,
          boxSizing: "border-box",
        }}
      >
        <div
          dir={isLatin ? "ltr" : "rtl"}
          style={{
            fontFamily: isLatin ? LATIN_FONT : ARABIC_FONT,
            fontSize: valFontSize,
            fontWeight: 900,
            color: textColor,
            lineHeight: 1.05,
            maxWidth: "100%",
            whiteSpace: "nowrap",
          }}
        >
          {trimmed}
        </div>
        {caption ? (
          <div
            style={{
              fontFamily: ARABIC_FONT,
              fontSize: capFontSize,
              fontWeight: 700,
              color,
              lineHeight: 1.2,
              maxWidth: "100%",
            }}
          >
            {caption}
          </div>
        ) : null}
      </div>
    </div>
  );
};

export const TechIcon: React.FC<{ name?: string; color: string; size?: number }> = ({
  name = "server",
  color,
  size = 38,
}) => {
  const k = (name || "server").toLowerCase();
  const c = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: color,
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
  };
  if (k.includes("wifi") || k.includes("speed") || k.includes("signal")) {
    return (
      <svg {...c}>
        <path d="M5 12.55a11 11 0 0 1 14.08 0" />
        <path d="M1.42 9a16 16 0 0 1 21.16 0" />
        <path d="M8.53 16.11a6 6 0 0 1 6.95 0" />
        <line x1="12" y1="20" x2="12.01" y2="20" />
      </svg>
    );
  }
  if (k.includes("video") || k.includes("play") || k.includes("stream")) {
    return (
      <svg {...c}>
        <rect x="2" y="4" width="20" height="16" rx="3" />
        <polygon points="10 9 16 12 10 15 10 9" fill={color} />
      </svg>
    );
  }
  if (k.includes("zap") || k.includes("fast") || k.includes("bolt")) {
    return (
      <svg {...c}>
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
      </svg>
    );
  }
  if (k.includes("cloud")) {
    return (
      <svg {...c}>
        <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" />
      </svg>
    );
  }
  if (k.includes("shield") || k.includes("sec") || k.includes("lock")) {
    return (
      <svg {...c}>
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
        <path d="m9 12 2 2 4-4" />
      </svg>
    );
  }
  if (k.includes("db") || k.includes("data")) {
    return (
      <svg {...c}>
        <ellipse cx="12" cy="5" rx="9" ry="3" />
        <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
        <path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3" />
      </svg>
    );
  }
  if (k.includes("net") || k.includes("globe")) {
    return (
      <svg {...c}>
        <circle cx="12" cy="12" r="9" />
        <path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" />
      </svg>
    );
  }
  if (k.includes("code") || k.includes("term")) {
    return (
      <svg {...c}>
        <polyline points="16 18 22 12 16 6" />
        <polyline points="8 6 2 12 8 18" />
      </svg>
    );
  }
  if (k.includes("chart") || k.includes("bar") || k.includes("stat")) {
    return (
      <svg {...c}>
        <line x1="18" y1="20" x2="18" y2="10" />
        <line x1="12" y1="20" x2="12" y2="4" />
        <line x1="6" y1="20" x2="6" y2="14" />
      </svg>
    );
  }
  if (k.includes("layer") || k.includes("stack")) {
    return (
      <svg {...c}>
        <polygon points="12 2 2 7 12 12 22 7 12 2" />
        <polyline points="2 17 12 22 22 17" />
        <polyline points="2 12 12 17 22 12" />
      </svg>
    );
  }
  return (
    <svg {...c}>
      <rect x="2" y="3" width="20" height="8" rx="2" />
      <rect x="2" y="13" width="20" height="8" rx="2" />
      <circle cx="6" cy="7" r="1" fill={color} />
      <circle cx="6" cy="17" r="1" fill={color} />
    </svg>
  );
};
