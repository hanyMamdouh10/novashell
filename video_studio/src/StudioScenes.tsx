import React from "react";
import { Img, staticFile } from "remotion";
import { SmartTechIcon, detectTechBrand } from "./TechBrandIcons";
import {
  DynamicPalette,
  ARABIC_FONT,
  LATIN_FONT,
  anim,
  range,
  MixedText,
  RadialGauge,
  TechIcon,
} from "./motionKit";

const MONO_FONT = "'JetBrains Mono', 'Fira Code', 'DejaVu Sans Mono', monospace";

export type SafeZone =
  | "top_left"
  | "top_right"
  | "bottom_left"
  | "bottom_right"
  | "left_mid"
  | "right_mid"
  | "center_lower";

export interface StudioCardItem {
  title?: string;
  subtitle?: string;
  badge?: string;
  icon?: string;
  tone?: "positive" | "negative" | "warning" | "accent" | "neutral";
  level?: number;
}

export interface StudioSceneData {
  id?: string;
  layout?:
    | "full"
    | "pip"
    | "split"
    | "full_graphic"
    | "side_card"
    | "callout"
    | "stamp"
    | "lower_third";
  template?:
    | "none"
    | "kinetic_callout"
    | "kinetic_stamp"
    | "lower_third_note"
    | "compare"
    | "status_focus"
    | "steps_flow"
    | "concept_grid"
    | "code_terminal"
    | "architecture_flow"
    | "stat_hero"
    | "image_showcase"
    | "screen_spotlight"
    | "roadmap_path";
  zone?: SafeZone;
  camera?: "wide" | "punch_in" | "slow_in" | "slow_out";
  card_side?: "auto" | "left" | "right";
  card_enter?: "slide" | "scale" | "rise" | "fade";
  scene_accent?: string;
  progress_badge?: string;
  importance?: number;
  title?: string;
  subtitle?: string;
  icon?: string;
  tone?: "positive" | "negative" | "warning" | "accent" | "neutral";
  gauge_label?: string;
  gauge_caption?: string;
  gauge_level?: number;
  stat_value?: string;
  stat_unit?: string;
  code_lines?: string[];
  image?: string;
  image_caption?: string;
  focus_box?: { x: number; y: number; w: number; h: number };
  cards?: StudioCardItem[];
  elements?: string[];
  step_times?: number[];
  footer_note?: string;
  faceAnchor?: { x: number; y: number };
}

export interface StudioSceneProps {
  scene: StudioSceneData;
  localFrame: number;
  sceneFrames: number;
  fps: number;
  palette: DynamicPalette;
  isWide?: boolean;
  inSideCard?: boolean;
}

const TONE_HEX: Record<string, string> = {
  positive: "#34d399",
  negative: "#f87171",
  warning: "#fbbf24",
  neutral: "#94a3b8",
};

const resolveTone = (tone: string | undefined, palette: DynamicPalette): string => {
  if (!tone || tone === "accent") return palette.accent;
  return TONE_HEX[tone] || palette.accent;
};

const clamp01 = (v: number | undefined, fallback = 0.65): number => {
  if (typeof v !== "number" || Number.isNaN(v)) return fallback;
  return Math.max(0.05, Math.min(1, v));
};

const isPureLatin = (s: string) => {
  const t = (s || "").trim();
  if (!t) return false;
  return !/[\u0600-\u06FF]/.test(t) && /[A-Za-z0-9]/.test(t);
};

const safeAnim = (f: number, s: number, e: number, mode: "out" | "inOut" = "out") =>
  anim(f, s, Math.max(s + 2, e), mode);

const computeStepFrames = (
  count: number,
  sceneFrames: number,
  fps: number,
  stepTimes?: number[]
): number[] => {
  const n = Math.max(1, count);
  if (Array.isArray(stepTimes) && stepTimes.length >= n) {
    const out: number[] = [];
    for (let i = 0; i < n; i++) {
      const raw = Math.round(Math.max(0, Number(stepTimes[i]) || 0) * fps);
      const prev = i === 0 ? -4 : out[i - 1];
      out.push(Math.min(Math.max(prev + 4, raw), Math.max(2, sceneFrames - 8)));
    }
    return out;
  }
  const span = Math.max(n * 6, Math.round(sceneFrames * 0.72));
  return Array.from({ length: n }, (_, i) =>
    i === 0 ? 0 : Math.min(sceneFrames - 8, Math.round((i / n) * span))
  );
};

const cubicPoint = (
  p0: [number, number],
  c1: [number, number],
  c2: [number, number],
  p1: [number, number],
  t: number
): [number, number] => {
  const u = 1 - t;
  const x = u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p1[0];
  const y = u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p1[1];
  return [x, y];
};

const HeaderBar: React.FC<{
  title?: string;
  badge?: string;
  icon?: string;
  color: string;
  palette: DynamicPalette;
  compact: boolean;
  isWide: boolean;
}> = ({ title, badge, icon, color, palette, compact, isWide }) => {
  if (!title && !badge) return null;
  const badgeLatin = isPureLatin(badge || "");
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: compact ? 8 : 11, width: "100%", boxSizing: "border-box" }}>
      {badge && (
        <div dir={badgeLatin ? "ltr" : "rtl"} style={{ fontFamily: badgeLatin ? LATIN_FONT : ARABIC_FONT, fontSize: isWide ? 19 : 23, fontWeight: 800, color, background: `${color}1f`, border: `1.5px solid ${color}66`, padding: "4px 18px", borderRadius: 999, letterSpacing: badgeLatin ? "0.04em" : "0" }}>
          {badge}
        </div>
      )}
      {title && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: compact ? 12 : 16, width: "100%" }}>
          <div style={{ width: compact || isWide ? 52 : 66, height: compact || isWide ? 52 : 66, borderRadius: compact || isWide ? 15 : 19, background: `${color}22`, border: `2px solid ${color}66`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
            <SmartTechIcon name={icon || "layer"} textHint={title} color={color} size={compact || isWide ? 30 : 38} />
          </div>
          <div style={{ fontSize: compact ? 34 : isWide ? 38 : 44, fontWeight: 900, color: palette.text, lineHeight: 1.25, textAlign: "center" }}>
            <MixedText text={title} accentLatin={color} />
          </div>
        </div>
      )}
    </div>
  );
};

const FooterBanner: React.FC<{
  text?: string;
  color: string;
  palette: DynamicPalette;
  compact: boolean;
  isWide: boolean;
  highlight?: boolean;
  opacity?: number;
}> = ({ text, color, palette, compact, isWide, highlight = false, opacity = 1 }) => {
  if (!text || !text.trim()) return null;
  return (
    <div style={{ width: "100%", background: highlight ? `${color}18` : palette.cardBg, border: `1.5px solid ${highlight ? `${color}66` : palette.cardBorder}`, borderRadius: 18, padding: compact || isWide ? "12px 20px" : "18px 24px", fontSize: compact || isWide ? 24 : 29, fontWeight: 800, color: palette.text, textAlign: "center", opacity, boxSizing: "border-box" }}>
      <MixedText text={text} accentLatin={color} />
    </div>
  );
};

const CODE_KEYWORDS = new Set([
  "docker", "kubectl", "aws", "git", "sudo", "curl", "python", "python3", "npm", "npx",
  "ssh", "systemctl", "terraform", "select", "from", "where", "insert", "def", "class",
  "const", "let", "return", "import", "export", "async", "await", "if", "else", "for",
  "while", "run", "build", "compose", "up", "apply", "plan",
]);

const renderCodeLine = (line: string, accent: string, accent2: string, textColor: string) => {
  const trimmed = line.trim();
  if (trimmed.startsWith("#") || trimmed.startsWith("//")) return <span style={{ color: "#8b949e" }}>{line}</span>;
  return line.split(/(\s+)/).map((tok, idx) => {
    if (!tok) return null;
    if (tok === "$" || tok === ">" || tok === "->" || tok === "|") return <span key={idx} style={{ color: accent2, fontWeight: 900 }}>{tok}</span>;
    if (tok.startsWith("-")) return <span key={idx} style={{ color: "#fbbf24" }}>{tok}</span>;
    if (CODE_KEYWORDS.has(tok) || CODE_KEYWORDS.has(tok.toLowerCase())) return <span key={idx} style={{ color: accent, fontWeight: 800 }}>{tok}</span>;
    if (/^["'`].*["'`]$/.test(tok)) return <span key={idx} style={{ color: "#a5d6ff" }}>{tok}</span>;
    return <span key={idx} style={{ color: textColor }}>{tok}</span>;
  });
};

export const StudioScene: React.FC<StudioSceneProps> = ({
  scene,
  localFrame,
  sceneFrames,
  fps,
  palette,
  isWide = false,
  inSideCard = false,
}) => {
  if (scene.template === "none" || scene.layout === "full") return null;

  const compact = scene.layout === "split" || inSideCard;
  const isFullGraphic = scene.layout === "full_graphic";
  const toneColor = resolveTone(scene.tone, palette);

  const enter = safeAnim(localFrame, 0, 7, "out");
  const midEnd = Math.max(20, Math.round(sceneFrames * 0.58));
  const lateStart = Math.max(10, Math.round(sceneFrames * 0.34));
  const lateEnd = Math.max(lateStart + 10, Math.round(sceneFrames * 0.72));

  const cards: StudioCardItem[] = Array.isArray(scene.cards) ? scene.cards.filter(Boolean) : [];
  const elements: string[] = Array.isArray(scene.elements) ? scene.elements.filter(Boolean) : [];
  const codeLines: string[] = Array.isArray(scene.code_lines) ? scene.code_lines.filter(Boolean) : [];

  const template =
    scene.layout === "stamp"
      ? "kinetic_stamp"
      : scene.layout === "lower_third"
        ? "lower_third_note"
        : scene.layout === "callout"
          ? "kinetic_callout"
          : scene.template ||
            (scene.image
              ? "image_showcase"
              : codeLines.length > 0
                ? "code_terminal"
                : scene.stat_value
                  ? "stat_hero"
                  : cards.length >= 4
                    ? "roadmap_path"
                    : cards.length === 2
                      ? "compare"
                      : scene.gauge_label
                        ? "status_focus"
                        : "concept_grid");

  // =========================================================================
  // A) KINETIC_STAMP — Cinema-Grade Box-Free Punch with Invisible Scrim
  // =========================================================================
  if (template === "kinetic_stamp") {
    const popIn = safeAnim(localFrame, 0, 6, "out");
    const settle = safeAnim(localFrame, 6, 13, "inOut");
    const scale = localFrame < 6 ? range(popIn, 0.84, 1.04) : range(settle, 1.04, 1.0);
    const barSweep = safeAnim(localFrame, 3, 14, "out");
    const titleLatin = isPureLatin(scene.title || "");
    const isCenter = scene.zone === "center_lower" || !isWide;
    const alignRight = !isCenter && (scene.zone || "").includes("right");
    const alignLeft = !isCenter && (scene.zone || "").includes("left");
    const alignItems = isCenter ? "center" : alignRight ? "flex-end" : alignLeft ? "flex-start" : "center";
    const textAlign: "right" | "left" | "center" = isCenter ? "center" : alignRight ? "right" : alignLeft ? "left" : "center";

    return (
      <div
        dir={titleLatin ? "ltr" : "rtl"}
        style={{
          position: "relative",
          display: "flex",
          flexDirection: "column",
          alignItems,
          gap: 10,
          padding: isCenter ? "24px 56px" : "22px 32px",
          opacity: popIn,
          transform: `translateY(${range(popIn, 18, 0)}px) scale(${scale})`,
          fontFamily: ARABIC_FONT,
          maxWidth: "100%",
        }}
      >
        {/* Invisible feathered radial scrim — guarantees 100% legibility over bright/busy walls with ZERO box edges */}
        <div
          style={{
            position: "absolute",
            inset: isCenter ? "-28px -72px" : "-36px -56px",
            background: "radial-gradient(ellipse at center, rgba(7, 11, 20, 0.72) 0%, rgba(7, 11, 20, 0.44) 48%, rgba(7, 11, 20, 0) 76%)",
            pointerEvents: "none",
            zIndex: 0,
          }}
        />

        <div
          style={{
            position: "relative",
            zIndex: 1,
            fontFamily: titleLatin ? LATIN_FONT : ARABIC_FONT,
            fontSize: isCenter ? (isWide ? 82 : 76) : (isWide ? 66 : 68),
            fontWeight: 900,
            color: "#ffffff",
            lineHeight: 1.1,
            textAlign,
            letterSpacing: titleLatin ? "-0.02em" : "0",
            WebkitTextStroke: "1.5px rgba(7, 11, 20, 0.55)",
            textShadow: `0 8px 28px rgba(0, 0, 0, 0.92), 0 2px 6px rgba(0, 0, 0, 0.95), 0 0 38px ${toneColor}55`,
          }}
        >
          <MixedText text={scene.title || ""} accentLatin="#ffffff" />
        </div>

        <div
          style={{
            position: "relative",
            zIndex: 1,
            width: `${Math.round(barSweep * 100)}%`,
            minWidth: 56,
            maxWidth: isCenter ? 320 : 220,
            height: 7,
            borderRadius: 99,
            background: `linear-gradient(90deg, ${toneColor}, ${palette.accent2})`,
            boxShadow: `0 0 20px ${toneColor}cc`,
          }}
        />
      </div>
    );
  }

  // =========================================================================
  // B) LOWER_THIRD_NOTE — Broadcast-Grade Editorial Strip (Mobile-Readable)
  // =========================================================================
  if (template === "lower_third_note") {
    const barGrow = safeAnim(localFrame, 0, 8, "out");
    const textSlide = safeAnim(localFrame, 3, 12, "out");
    const titleLatin = isPureLatin(scene.title || "");

    return (
      <div
        dir="rtl"
        style={{
          display: "inline-flex",
          alignItems: "stretch",
          gap: 18,
          padding: isWide ? "16px 26px 16px 32px" : "18px 28px",
          background: "linear-gradient(90deg, rgba(7, 11, 20, 0.30) 0%, rgba(7, 11, 20, 0.84) 24%, rgba(7, 11, 20, 0.92) 100%)",
          backdropFilter: "blur(14px)",
          WebkitBackdropFilter: "blur(14px)",
          borderRadius: 18,
          boxShadow: "0 14px 38px rgba(0, 0, 0, 0.42)",
          fontFamily: ARABIC_FONT,
          maxWidth: "100%",
          opacity: barGrow,
          boxSizing: "border-box",
        }}
      >
        <div
          style={{
            width: 6,
            borderRadius: 99,
            background: toneColor,
            boxShadow: `0 0 18px ${toneColor}dd`,
            transform: `scaleY(${barGrow})`,
            transformOrigin: "top center",
            flexShrink: 0,
          }}
        />
        {detectTechBrand(`${scene.title || ""} ${scene.subtitle || ""}`, scene.icon) && (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
            <SmartTechIcon name={scene.icon} textHint={`${scene.title || ""} ${scene.subtitle || ""}`} color={toneColor} size={isWide ? 42 : 46} />
          </div>
        )}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 5,
            opacity: textSlide,
            transform: `translateX(${range(textSlide, 16, 0)}px)`,
          }}
        >
          <div
            dir={titleLatin ? "ltr" : "rtl"}
            style={{
              fontFamily: titleLatin ? LATIN_FONT : ARABIC_FONT,
              fontSize: isWide ? 34 : 38,
              fontWeight: 900,
              color: "#ffffff",
              lineHeight: 1.18,
              textShadow: "0 2px 10px rgba(0,0,0,0.8)",
            }}
          >
            <MixedText text={scene.title || ""} accentLatin="#ffffff" />
          </div>
          {scene.subtitle && (
            <div style={{ fontSize: isWide ? 24 : 27, fontWeight: 700, color: "#e2e8f0", lineHeight: 1.25 }}>
              <MixedText text={scene.subtitle} accentLatin={toneColor} />
            </div>
          )}
        </div>
      </div>
    );
  }

  // =========================================================================
  // C) KINETIC_CALLOUT — Sleek Compact Pill
  // =========================================================================
  if (template === "kinetic_callout") {
    const pop = safeAnim(localFrame, 0, 8, "out");
    const badgeLatin = isPureLatin(scene.progress_badge || "");
    return (
      <div
        dir="rtl"
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 14,
          background: "linear-gradient(135deg, rgba(11, 18, 34, 0.88) 0%, rgba(7, 11, 22, 0.92) 100%)",
          backdropFilter: "blur(18px)",
          WebkitBackdropFilter: "blur(18px)",
          border: `1.5px solid ${toneColor}80`,
          borderRight: `6px solid ${toneColor}`,
          borderRadius: 20,
          padding: isWide ? "14px 24px" : "16px 26px",
          boxShadow: `0 18px 46px rgba(0, 0, 0, 0.50), 0 0 28px ${toneColor}30`,
          opacity: pop,
          transform: `translateY(${range(pop, 12, 0)}px) scale(${range(pop, 0.92, 1)})`,
          maxWidth: "100%",
          fontFamily: ARABIC_FONT,
          boxSizing: "border-box",
        }}
      >
        <div style={{ width: isWide ? 48 : 54, height: isWide ? 48 : 54, borderRadius: 14, background: `${toneColor}24`, border: `1.5px solid ${toneColor}70`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
          <TechIcon name={scene.icon || "zap"} color={toneColor} size={isWide ? 26 : 30} />
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {scene.progress_badge && (
            <div dir={badgeLatin ? "ltr" : "rtl"} style={{ fontFamily: badgeLatin ? LATIN_FONT : ARABIC_FONT, fontSize: isWide ? 16 : 19, fontWeight: 800, color: toneColor, lineHeight: 1.1 }}>
              {scene.progress_badge}
            </div>
          )}
          <div style={{ fontSize: isWide ? 27 : 33, fontWeight: 900, color: "#ffffff", lineHeight: 1.25 }}>
            <MixedText text={scene.title || ""} accentLatin={toneColor} />
          </div>
          {scene.subtitle && (
            <div style={{ fontSize: isWide ? 18 : 22, fontWeight: 700, color: "#cbd5e1", lineHeight: 1.2 }}>
              <MixedText text={scene.subtitle} accentLatin={toneColor} />
            </div>
          )}
        </div>
      </div>
    );
  }

  const wrapStyle: React.CSSProperties = {
    width: "100%",
    maxHeight: inSideCard ? 780 : isWide ? 860 : compact ? 820 : isFullGraphic ? 1360 : 1040,
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: inSideCard ? 20 : isWide ? 22 : compact ? 18 : isFullGraphic ? 28 : 22,
    fontFamily: ARABIC_FONT,
    opacity: enter,
    transform: `translateY(${range(enter, 10, 0)}px)`,
    boxSizing: "border-box",
  };

  // 1) ROADMAP_PATH
  if (template === "roadmap_path") {
    const rawItems: StudioCardItem[] =
      cards.length >= 2
        ? cards.slice(0, 6)
        : (elements.length >= 2 ? elements : ["البداية", "التخطيط", "التنفيذ", "المراجعة"])
            .slice(0, 6)
            .map((el, i) => ({ title: el, icon: ["zap", "layer", "code", "shield", "cloud", "chart"][i % 6], tone: "accent" }));
    const n = rawItems.length;
    const stepFrames = computeStepFrames(n, sceneFrames, fps, scene.step_times);
    let activeIdx = 0;
    for (let i = 0; i < n; i++) if (localFrame >= stepFrames[i]) activeIdx = i;

    const useTwoColVertical = !isWide && !inSideCard && n >= 5;
    const vw = useTwoColVertical ? 840 : 820;
    const vh = useTwoColVertical ? 600 : n <= 3 ? 250 : 460;
    const coords: [number, number][] = [];
    if (useTwoColVertical) {
      const cols = [620, 220], rows = [110, 300, 490];
      for (let i = 0; i < n; i++) coords.push([Math.floor(i / 2) % 2 === 0 ? cols[i % 2] : cols[1 - (i % 2)], rows[Math.floor(i / 2)]]);
    } else if (n <= 3) {
      const xs = n === 2 ? [590, 230] : [675, 410, 145];
      for (let i = 0; i < n; i++) coords.push([xs[i], 105]);
    } else {
      const topCount = Math.ceil(n / 2), botCount = n - topCount;
      const topXs = topCount === 2 ? [620, 200] : [680, 410, 140];
      const botXs = botCount === 2 ? [200, 620] : [140, 410, 680];
      for (let i = 0; i < topCount; i++) coords.push([topXs[i], 112]);
      for (let i = 0; i < botCount; i++) coords.push([botXs[i], 324]);
    }

    const segments = [];
    for (let i = 0; i < n - 1; i++) {
      const p0 = coords[i], p1 = coords[i + 1];
      const sameRow = Math.abs(p0[1] - p1[1]) < 15;
      const c1: [number, number] = sameRow ? [p0[0] + (p1[0] - p0[0]) * 0.35, p0[1]] : [(p0[0] <= vw * 0.5 && p1[0] <= vw * 0.5 ? Math.min(p0[0], p1[0]) - 82 : Math.max(p0[0], p1[0]) + 82), p0[1]];
      const c2: [number, number] = sameRow ? [p0[0] + (p1[0] - p0[0]) * 0.65, p1[1]] : [c1[0], p1[1]];
      segments.push({ p0, c1, c2, p1, d: `M ${p0[0]} ${p0[1]} C ${c1[0]} ${c1[1]}, ${c2[0]} ${c2[1]}, ${p1[0]} ${p1[1]}`, progress: safeAnim(localFrame, stepFrames[i], stepFrames[i + 1], "inOut"), isActiveSeg: localFrame >= stepFrames[i] && localFrame < stepFrames[i + 1] });
    }

    const nodeDia = inSideCard ? 74 : isWide ? 84 : useTwoColVertical ? 76 : 82;
    const pulse = 0.5 + 0.5 * Math.sin(localFrame * 0.24);
    const overallProgress = n > 1 ? Math.min(1, (localFrame - stepFrames[0]) / Math.max(8, stepFrames[n - 1] - stepFrames[0])) : 1;

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge || `${n} مراحل`} icon={scene.icon || "zap"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "68%", height: 7, borderRadius: 99, background: "rgba(148,163,184,0.16)", overflow: "hidden" }}>
          <div style={{ width: `${Math.max(8, Math.min(100, overallProgress * 100))}%`, height: "100%", borderRadius: 99, background: `linear-gradient(90deg, ${palette.accent2}, ${toneColor})`, boxShadow: `0 0 12px ${toneColor}` }} />
        </div>
        <div style={{ position: "relative", width: "100%", aspectRatio: `${vw} / ${vh}`, maxHeight: inSideCard ? 470 : isWide ? 540 : useTwoColVertical ? 640 : 520, boxSizing: "border-box" }}>
          <svg viewBox={`0 0 ${vw} ${vh}`} preserveAspectRatio="xMidYMid meet" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", overflow: "visible" }}>
            <defs>
              <filter id="novaRoadGlow" x="-40%" y="-40%" width="180%" height="180%">
                <feGaussianBlur stdDeviation="5" result="blur" />
                <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
            </defs>
            {segments.map((seg, i) => <path key={`bg-${i}`} d={seg.d} fill="none" stroke="rgba(148,163,184,0.22)" strokeWidth="4" strokeDasharray="8 8" strokeLinecap="round" />)}
            {segments.map((seg, i) => seg.progress > 0.01 ? <path key={`fg-${i}`} d={seg.d} fill="none" stroke={toneColor} strokeWidth="5" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - seg.progress} filter="url(#novaRoadGlow)" /> : null)}
            {segments.map((seg, i) => {
              if (!seg.isActiveSeg || seg.progress <= 0.02 || seg.progress >= 0.99) return null;
              const [cx, cy] = cubicPoint(seg.p0, seg.c1, seg.c2, seg.p1, seg.progress);
              return <g key={`dot-${i}`}><circle cx={cx} cy={cy} r="12" fill={toneColor} opacity="0.28" /><circle cx={cx} cy={cy} r="6" fill="#ffffff" /></g>;
            })}
          </svg>
          {rawItems.map((item, i) => {
            const [nx, ny] = coords[i];
            const reached = localFrame >= stepFrames[i], isActive = i === activeIdx;
            const popP = safeAnim(localFrame, stepFrames[i], stepFrames[i] + 10, "out");
            const nColor = resolveTone(item.tone || scene.tone, palette);
            return (
              <div key={i} style={{ position: "absolute", left: `${(nx / vw) * 100}%`, top: `${(ny / vh) * 100}%`, transform: "translate(-50%, -50%)", display: "flex", flexDirection: "column", alignItems: "center", width: useTwoColVertical ? "44%" : n <= 2 ? "44%" : "31%", pointerEvents: "none" }}>
                <div style={{ position: "relative", width: nodeDia, height: nodeDia, borderRadius: "50%", background: reached ? `radial-gradient(circle at 35% 30%, ${nColor}38, rgba(10,17,32,0.96) 72%)` : "rgba(15,23,42,0.88)", border: `${isActive ? 3.5 : 2.5}px solid ${reached ? nColor : "rgba(148,163,184,0.28)"}`, boxShadow: isActive ? `0 0 ${24 + pulse * 18}px ${nColor}aa, inset 0 0 18px ${nColor}44` : reached ? `0 0 14px ${nColor}44` : "0 8px 22px rgba(0,0,0,0.45)", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${isActive ? range(popP, 0.9, 1.12) : reached ? 1.0 : 0.92})`, opacity: reached ? 1 : 0.44 }}>
                  {isActive && <div style={{ position: "absolute", inset: -10 - pulse * 6, borderRadius: "50%", border: `2px solid ${nColor}`, opacity: 0.45 * (1 - pulse * 0.55) }} />}
                  <SmartTechIcon name={item.icon || "layer"} textHint={item.title} color={reached ? nColor : "#64748b"} size={Math.round(nodeDia * 0.50)} />
                  <div dir="ltr" style={{ position: "absolute", top: -7, right: -6, width: 26, height: 26, borderRadius: "50%", background: reached ? nColor : "#334155", color: reached ? "#070b14" : "#cbd5e1", fontFamily: LATIN_FONT, fontSize: 15, fontWeight: 900, display: "flex", alignItems: "center", justifyContent: "center", border: "2px solid #070b14" }}>{i + 1}</div>
                </div>
                <div style={{ position: "absolute", top: nodeDia + 10, width: "100%", textAlign: "center", opacity: reached ? 1 : 0.46, display: "flex", flexDirection: "column", alignItems: "center", gap: 3 }}>
                  <div style={{ fontSize: inSideCard || isWide ? 22 : 24, fontWeight: isActive ? 900 : 800, color: isActive ? "#ffffff" : palette.text, lineHeight: 1.22, textShadow: isActive ? `0 0 12px ${nColor}66` : "none" }}>
                    <MixedText text={item.title || ""} accentLatin={nColor} />
                  </div>
                  {item.subtitle && <div style={{ fontSize: inSideCard || isWide ? 19 : 20, fontWeight: 700, color: "#cbd5e1", lineHeight: 1.22 }}><MixedText text={item.subtitle} accentLatin={nColor} /></div>}
                </div>
              </div>
            );
          })}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight />
      </div>
    );
  }

  // 2B) SCREEN_SPOTLIGHT — Dynamic Zoom & Highlight Box over Screenshots/Console
  if (template === "screen_spotlight" && scene.image) {
    const fb = scene.focus_box || { x: 25, y: 25, w: 50, h: 32 };
    const fx = Math.max(5, Math.min(85, Number(fb.x) || 25));
    const fy = Math.max(5, Math.min(85, Number(fb.y) || 25));
    const fw = Math.max(12, Math.min(90, Number(fb.w) || 50));
    const fh = Math.max(12, Math.min(90, Number(fb.h) || 32));
    const cx = fx + fw / 2;
    const cy = fy + fh / 2;
    const zoomP = safeAnim(localFrame, 6, Math.min(28, Math.max(14, sceneFrames - 8)), "inOut");
    const zoomScale = range(zoomP, 1.0, 1.42);
    const imgH = inSideCard ? 440 : isWide ? 540 : compact ? 490 : isFullGraphic ? 880 : 650;

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge || "SPOTLIGHT"} icon={scene.icon || "code"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", background: "#0b101b", border: `2px solid ${toneColor}77`, borderRadius: 24, overflow: "hidden", boxShadow: "0 24px 56px rgba(0,0,0,0.52)", boxSizing: "border-box" }}>
          <div style={{ position: "relative", width: "100%", height: imgH, overflow: "hidden", background: "#070b14" }}>
            <div
              style={{
                position: "relative",
                width: "100%",
                height: "100%",
                transform: `scale(${zoomScale})`,
                transformOrigin: `${cx}% ${cy}%`,
              }}
            >
              <Img src={staticFile(scene.image)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              {/* Dimming mask outside the spotlight box */}
              <div
                style={{
                  position: "absolute",
                  left: `${fx}%`,
                  top: `${fy}%`,
                  width: `${fw}%`,
                  height: `${fh}%`,
                  borderRadius: 12,
                  border: `3px solid ${toneColor}`,
                  boxShadow: `0 0 0 9999px rgba(7, 11, 20, ${0.58 * zoomP}), 0 0 28px ${toneColor}cc`,
                  opacity: zoomP,
                  boxSizing: "border-box",
                }}
              />
            </div>
          </div>
        </div>
        <FooterBanner text={scene.image_caption || scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight />
      </div>
    );
  }

  // 2) IMAGE_SHOWCASE
  if (template === "image_showcase" && scene.image) {
    const zoomT = safeAnim(localFrame, 0, Math.max(24, sceneFrames), "inOut");
    const imgH = inSideCard ? 440 : isWide ? 540 : compact ? 490 : isFullGraphic ? 880 : 650;
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", background: "#0b101b", border: `2px solid ${toneColor}66`, borderRadius: 24, overflow: "hidden", boxShadow: "0 24px 56px rgba(0,0,0,0.48)", boxSizing: "border-box" }}>
          {scene.subtitle && (
            <div dir="ltr" style={{ background: "#161d2e", padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: `1px solid ${palette.cardBorder}` }}>
              <div style={{ display: "flex", gap: 8 }}>
                <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#f87171", display: "inline-block" }} />
                <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#fbbf24", display: "inline-block" }} />
                <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#34d399", display: "inline-block" }} />
              </div>
              <div style={{ fontFamily: LATIN_FONT, fontSize: 19, fontWeight: 700, color: palette.muted }}>{scene.subtitle}</div>
              <div style={{ width: 46 }} />
            </div>
          )}
          <div style={{ width: "100%", height: imgH, overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center", background: "#070b14", padding: 12, boxSizing: "border-box" }}>
            <Img src={staticFile(scene.image)} style={{ width: "100%", height: "100%", objectFit: "contain", borderRadius: 12, transform: `scale(${range(zoomT, 1.0, 1.05)})` }} />
          </div>
        </div>
        <FooterBanner text={scene.image_caption || scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight />
      </div>
    );
  }

  // 3) COMPARE
  if (template === "compare") {
    const pair: StudioCardItem[] =
      cards.length >= 2
        ? cards.slice(0, 2)
        : [{ title: elements[0] || scene.title || "الخيار الأول", icon: "zap", tone: "positive", level: 0.88 }, { title: elements[1] || "الخيار الثاني", icon: "chart", tone: "negative", level: 0.3 }];
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18, alignItems: "stretch" }}>
          {pair.map((card, idx) => {
            const cColor = resolveTone(card.tone, palette);
            const targetLevel = clamp01(card.level, idx === 0 ? 0.88 : 0.32);
            const barT = safeAnim(localFrame, idx === 0 ? 2 : 8, idx === 0 ? 20 : midEnd, "out");
            const badgeT = safeAnim(localFrame, idx === 0 ? 2 : 10, idx === 0 ? 12 : 20, "out");
            const badgeLatin = isPureLatin(card.badge || "");
            return (
              <div key={idx} style={{ background: palette.cardBg, border: `2px solid ${cColor}66`, borderRadius: 24, padding: inSideCard || compact ? "22px 18px" : "32px 24px", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", gap: inSideCard ? 14 : 20, boxShadow: "0 18px 40px rgba(0,0,0,0.36)", minHeight: inSideCard ? (card.subtitle || card.badge ? 255 : 195) : compact ? 340 : 420, boxSizing: "border-box" }}>
                <div style={{ width: inSideCard ? 60 : 76, height: inSideCard ? 60 : 76, borderRadius: 18, background: `${cColor}20`, border: `2px solid ${cColor}55`, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <SmartTechIcon name={card.icon || (idx === 0 ? "zap" : "chart")} textHint={card.title} color={cColor} size={inSideCard ? 36 : 44} />
                </div>
                <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ fontSize: inSideCard ? 28 : compact ? 31 : 36, fontWeight: 900, color: palette.text, lineHeight: 1.28 }}><MixedText text={card.title || ""} accentLatin={cColor} /></div>
                  {card.subtitle && <div style={{ fontSize: inSideCard ? 20 : 24, fontWeight: 700, color: "#cbd5e1", lineHeight: 1.3 }}><MixedText text={card.subtitle} accentLatin={cColor} /></div>}
                </div>
                <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 10, alignItems: "center" }}>
                  <div style={{ width: "100%", height: 15, borderRadius: 8, background: palette.subBg, border: `1px solid ${palette.cardBorder}`, overflow: "hidden" }}>
                    <div style={{ width: `${Math.max(8, targetLevel * barT * 100)}%`, height: "100%", borderRadius: 8, background: cColor }} />
                  </div>
                  {card.badge && <div dir={badgeLatin ? "ltr" : "rtl"} style={{ fontFamily: badgeLatin ? LATIN_FONT : ARABIC_FONT, fontSize: inSideCard ? 20 : 24, fontWeight: 900, color: cColor, background: `${cColor}1f`, border: `2px solid ${cColor}66`, padding: "6px 20px", borderRadius: 999, opacity: badgeT }}>{card.badge}</div>}
                </div>
              </div>
            );
          })}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
      </div>
    );
  }

  // 4) CODE_TERMINAL
  if (template === "code_terminal") {
    const lines = (codeLines.length > 0 ? codeLines : elements.length > 0 ? elements : ["$ echo 'ready'"]).slice(0, 7);
    const stepFrames = computeStepFrames(lines.length, sceneFrames, fps, scene.step_times);
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "code"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div dir="ltr" style={{ width: "100%", background: "#0b101b", border: `2px solid ${toneColor}55`, borderRadius: 24, overflow: "hidden", boxShadow: "0 22px 50px rgba(0,0,0,0.5)", boxSizing: "border-box" }}>
          <div style={{ background: "#161d2e", padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: `1px solid ${palette.cardBorder}` }}>
            <div style={{ display: "flex", gap: 8 }}>
              <span style={{ width: 13, height: 13, borderRadius: "50%", background: "#f87171", display: "inline-block" }} />
              <span style={{ width: 13, height: 13, borderRadius: "50%", background: "#fbbf24", display: "inline-block" }} />
              <span style={{ width: 13, height: 13, borderRadius: "50%", background: "#34d399", display: "inline-block" }} />
            </div>
            <div style={{ fontFamily: MONO_FONT, fontSize: 20, fontWeight: 700, color: palette.muted }}>{scene.subtitle || "terminal"}</div>
            <div style={{ width: 48 }} />
          </div>
          <div style={{ padding: inSideCard || compact ? "20px 22px" : "28px 30px", display: "flex", flexDirection: "column", gap: 12, fontFamily: MONO_FONT, fontSize: inSideCard ? 22 : 27, fontWeight: 700, lineHeight: 1.45, textAlign: "left" }}>
            {lines.map((ln, idx) => {
              const startF = stepFrames[idx], nextF = idx < lines.length - 1 ? stepFrames[idx + 1] : sceneFrames;
              const lineP = safeAnim(localFrame, startF, Math.min(nextF, startF + 18), "out");
              const shown = ln.slice(0, Math.max(idx === 0 ? 4 : 0, Math.round(ln.length * lineP)));
              const isActive = localFrame >= startF && localFrame < nextF + 6;
              return (
                <div key={idx} style={{ display: "flex", alignItems: "flex-start", gap: 12, opacity: idx === 0 ? 1 : lineP > 0.02 ? 1 : 0.16, background: isActive ? `${toneColor}16` : "transparent", borderRadius: 10, padding: "4px 10px" }}>
                  <span style={{ color: "#475569", userSelect: "none", minWidth: 24 }}>{idx + 1}</span>
                  <div style={{ flex: 1, wordBreak: "break-word" }}>
                    {renderCodeLine(shown, toneColor, palette.accent2, "#f8fafc")}
                    {isActive && lineP < 0.99 && <span style={{ display: "inline-block", width: 9, height: 22, background: toneColor, marginLeft: 4, verticalAlign: "middle" }} />}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight />
      </div>
    );
  }

  // 5) ARCHITECTURE_FLOW
  if (template === "architecture_flow") {
    const nodes: StudioCardItem[] =
      cards.length >= 2 ? cards.slice(0, 4) : (elements.length >= 2 ? elements : ["Client", "Server", "Database"]).slice(0, 4).map((el, i) => ({ title: el, icon: i === 0 ? "net" : i === 1 ? "server" : "db", tone: i === 0 ? "accent" : i === 1 ? "positive" : "warning" }));
    const stepFrames = computeStepFrames(nodes.length, sceneFrames, fps, scene.step_times);
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "cloud"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 0 }}>
          {nodes.map((node, idx) => {
            const nColor = resolveTone(node.tone || scene.tone, palette);
            const nodeP = safeAnim(localFrame, stepFrames[idx], stepFrames[idx] + 10, "out");
            const nextF = idx < nodes.length - 1 ? stepFrames[idx + 1] : sceneFrames;
            const linkP = safeAnim(localFrame, stepFrames[idx], Math.min(sceneFrames - 4, nextF), "out");
            const badgeLatin = isPureLatin(node.badge || "");
            const connH = inSideCard ? 28 : compact ? 32 : 42;
            return (
              <React.Fragment key={idx}>
                <div style={{ width: "100%", background: palette.cardBg, border: `2px solid ${nodeP > 0.3 ? `${nColor}88` : palette.cardBorder}`, borderRadius: 22, padding: inSideCard || compact ? "14px 20px" : "22px 28px", display: "flex", alignItems: "center", gap: 16, boxShadow: nodeP > 0.5 ? `0 12px 30px ${nColor}22` : "0 10px 24px rgba(0,0,0,0.3)", opacity: Math.max(idx === 0 ? 1 : 0.32, nodeP), transform: `translateY(${range(nodeP, 10, 0)}px)`, boxSizing: "border-box" }}>
                  <div style={{ width: inSideCard ? 50 : 60, height: inSideCard ? 50 : 60, borderRadius: 15, background: `${nColor}22`, border: `2px solid ${nColor}`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                    <SmartTechIcon name={node.icon || "server"} textHint={node.title} color={nColor} size={inSideCard ? 30 : 36} />
                  </div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: inSideCard ? 26 : 32, fontWeight: 900, color: palette.text, lineHeight: 1.25 }}><MixedText text={node.title || ""} accentLatin={nColor} /></div>
                    {node.subtitle && <div style={{ fontSize: inSideCard ? 19 : 23, fontWeight: 700, color: "#cbd5e1", marginTop: 2 }}><MixedText text={node.subtitle} accentLatin={nColor} /></div>}
                  </div>
                  {node.badge && <div dir={badgeLatin ? "ltr" : "rtl"} style={{ fontFamily: badgeLatin ? LATIN_FONT : ARABIC_FONT, fontSize: inSideCard ? 19 : 23, fontWeight: 900, color: nColor, background: `${nColor}20`, border: `1.5px solid ${nColor}66`, padding: "5px 15px", borderRadius: 12 }}>{node.badge}</div>}
                </div>
                {idx < nodes.length - 1 && (
                  <svg width="64" height={connH} viewBox={`0 0 64 ${connH}`} style={{ display: "block" }}>
                    <line x1="32" y1="2" x2="32" y2={connH - 8} stroke={`${nColor}44`} strokeWidth="4" strokeDasharray="6 6" />
                    <path d={`M 32 2 L 32 ${connH - 8}`} fill="none" stroke={nColor} strokeWidth="4" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - linkP} />
                    <circle cx="32" cy={range(linkP, 6, connH - 12)} r="5" fill={nColor} opacity={linkP > 0.05 ? 1 : 0} />
                    <path d={`M 22 ${connH - 14} L 32 ${connH - 4} L 42 ${connH - 14}`} fill="none" stroke={nColor} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" opacity={linkP} />
                  </svg>
                )}
              </React.Fragment>
            );
          })}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
      </div>
    );
  }

  // 6) STAT_HERO
  if (template === "stat_hero") {
    const rawStat = String(scene.stat_value || scene.gauge_label || "").trim();
    const numMatch = rawStat.match(/^(\d+(?:\.\d+)?)(.*)$/);
    const statT = safeAnim(localFrame, 2, Math.min(34, midEnd), "out");
    let displayStat = rawStat;
    if (numMatch) {
      const targetNum = parseFloat(numMatch[1]);
      const decimals = numMatch[1].includes(".") ? numMatch[1].split(".")[1].length : 0;
      displayStat = `${(targetNum * statT).toFixed(decimals)}${numMatch[2] || ""}`;
    }
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "chart"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", background: palette.cardBg, border: `2px solid ${toneColor}66`, borderRadius: 28, padding: inSideCard ? "28px 24px" : "44px 36px", display: "flex", flexDirection: "column", alignItems: "center", gap: 18, boxShadow: "0 22px 50px rgba(0,0,0,0.44)", boxSizing: "border-box" }}>
          <div dir="ltr" style={{ fontFamily: LATIN_FONT, fontSize: inSideCard ? 82 : 108, fontWeight: 900, color: toneColor, lineHeight: 1.05, transform: `scale(${range(safeAnim(localFrame, 0, 12, "out"), 0.88, 1)})` }}>{displayStat || "—"}</div>
          {(scene.stat_unit || scene.subtitle) && <div style={{ fontSize: inSideCard ? 28 : 36, fontWeight: 900, color: palette.text, textAlign: "center" }}><MixedText text={scene.stat_unit || scene.subtitle || ""} accentLatin={toneColor} /></div>}
          <div style={{ width: "100%", height: 12, borderRadius: 6, background: palette.subBg, overflow: "hidden" }}><div style={{ width: `${Math.max(10, statT * 100)}%`, height: "100%", borderRadius: 6, background: toneColor }} /></div>
          {elements.length > 0 && (
            <div style={{ width: "100%", display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 10 }}>
              {elements.slice(0, 3).map((el, i) => <div key={i} style={{ background: palette.subBg, border: `1.5px solid ${palette.cardBorder}`, borderRadius: 16, padding: "10px 20px", fontSize: inSideCard ? 22 : 26, fontWeight: 800, color: palette.text }}><MixedText text={el} accentLatin={toneColor} /></div>)}
            </div>
          )}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight opacity={Math.max(0.85, safeAnim(localFrame, lateStart, lateEnd, "out"))} />
      </div>
    );
  }

  // 7) STATUS_FOCUS
  if (template === "status_focus") {
    const gaugeTarget = clamp01(scene.gauge_level, 0.65);
    const gaugeT = safeAnim(localFrame, 2, midEnd, "out");
    const noteT = safeAnim(localFrame, 4, 16, "out");
    const footT = safeAnim(localFrame, lateStart, lateEnd, "out");
    const gaugeSize = inSideCard ? 185 : compact ? 205 : isFullGraphic ? 260 : 230;
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "shield"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", background: palette.cardBg, border: `2px solid ${toneColor}55`, borderRadius: 28, padding: inSideCard || compact ? "22px 24px" : "38px 34px", display: "flex", flexDirection: "column", alignItems: "center", gap: inSideCard ? 16 : 24, boxShadow: "0 22px 50px rgba(0,0,0,0.42)", boxSizing: "border-box" }}>
          {scene.subtitle && <div style={{ fontSize: inSideCard ? 26 : 34, fontWeight: 900, color: palette.text, textAlign: "center", lineHeight: 1.28 }}><MixedText text={scene.subtitle} accentLatin={toneColor} /></div>}
          {scene.gauge_label ? <RadialGauge progress={gaugeTarget * gaugeT} valueLabel={scene.gauge_label} caption={scene.gauge_caption || ""} color={toneColor} textColor={palette.text} size={gaugeSize} /> : <div style={{ width: 120, height: 120, borderRadius: "50%", background: `${toneColor}20`, border: `4px solid ${toneColor}`, display: "flex", alignItems: "center", justifyContent: "center" }}><TechIcon name={scene.icon || "zap"} color={toneColor} size={60} /></div>}
          {elements.length > 0 && (
            <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 10, opacity: noteT, transform: `translateY(${range(noteT, 10, 0)}px)` }}>
              {elements.slice(0, 3).map((el, i) => <div key={i} style={{ background: palette.subBg, border: `1.5px solid ${palette.cardBorder}`, borderRadius: 18, padding: inSideCard || compact ? "12px 18px" : "18px 24px", fontSize: inSideCard ? 23 : 28, fontWeight: 800, color: palette.text, textAlign: "center", lineHeight: 1.3 }}><MixedText text={el} accentLatin={toneColor} /></div>)}
            </div>
          )}
          <div style={{ width: "100%", height: 10, borderRadius: 5, background: palette.subBg, overflow: "hidden" }}><div style={{ width: `${Math.max(6, gaugeTarget * gaugeT * 100)}%`, height: "100%", borderRadius: 5, background: toneColor }} /></div>
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} highlight opacity={Math.max(0.85, footT)} />
      </div>
    );
  }

  // 8) STEPS_FLOW
  if (template === "steps_flow") {
    const steps: StudioCardItem[] = cards.length > 0 ? cards.slice(0, 4) : elements.slice(0, 4).map((el) => ({ title: el, icon: "layer", tone: scene.tone || "accent" }));
    const stepFrames = computeStepFrames(steps.length, sceneFrames, fps, scene.step_times);
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
        <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 0 }}>
          {steps.map((st, idx) => {
            const cColor = resolveTone(st.tone || scene.tone, palette);
            const p = safeAnim(localFrame, stepFrames[idx], stepFrames[idx] + 10, "out");
            const nextF = idx < steps.length - 1 ? stepFrames[idx + 1] : sceneFrames;
            const arrowP = safeAnim(localFrame, stepFrames[idx], Math.min(sceneFrames - 4, nextF), "out");
            const badgeLatin = isPureLatin(st.badge || "");
            return (
              <React.Fragment key={idx}>
                <div style={{ width: "100%", background: palette.cardBg, border: `2px solid ${p > 0.3 ? `${cColor}88` : palette.cardBorder}`, borderRadius: 22, padding: inSideCard || compact ? "14px 20px" : "22px 28px", display: "flex", alignItems: "center", gap: 16, opacity: Math.max(idx === 0 ? 1 : 0.32, p), transform: `translateY(${range(p, 10, 0)}px)`, boxSizing: "border-box" }}>
                  <div dir="ltr" style={{ width: inSideCard ? 48 : 58, height: inSideCard ? 48 : 58, borderRadius: 15, background: `${cColor}24`, border: `2px solid ${cColor}`, fontFamily: LATIN_FONT, fontSize: inSideCard ? 24 : 28, fontWeight: 900, color: cColor, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>{idx + 1}</div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: inSideCard ? 26 : 32, fontWeight: 900, color: palette.text, lineHeight: 1.28 }}><MixedText text={st.title || ""} accentLatin={cColor} /></div>
                    {st.subtitle && <div style={{ fontSize: inSideCard ? 19 : 23, fontWeight: 700, color: "#cbd5e1", marginTop: 2 }}><MixedText text={st.subtitle} accentLatin={cColor} /></div>}
                  </div>
                  {st.badge && <div dir={badgeLatin ? "ltr" : "rtl"} style={{ fontFamily: badgeLatin ? LATIN_FONT : ARABIC_FONT, fontSize: inSideCard ? 19 : 23, fontWeight: 800, color: cColor, background: `${cColor}1f`, padding: "5px 15px", borderRadius: 12 }}>{st.badge}</div>}
                </div>
                {idx < steps.length - 1 && (
                  <svg width="40" height={inSideCard ? 26 : compact ? 30 : 38} viewBox="0 0 40 44" style={{ display: "block" }}>
                    <path d="M 20 2 L 20 36" fill="none" stroke={cColor} strokeWidth="4" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - arrowP} />
                    <path d="M 10 27 L 20 38 L 30 27" fill="none" stroke={cColor} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" opacity={arrowP} />
                  </svg>
                )}
              </React.Fragment>
            );
          })}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
      </div>
    );
  }

  // 9) CONCEPT_GRID
  const items: StudioCardItem[] = cards.length > 0 ? cards.slice(0, 4) : elements.slice(0, 4).map((el) => ({ title: el, icon: scene.icon || "layer", tone: scene.tone || "accent" }));
  return (
    <div dir="rtl" style={wrapStyle}>
      <HeaderBar title={scene.title} badge={scene.progress_badge} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
      <div style={{ width: "100%", display: "grid", gridTemplateColumns: items.length >= 2 ? "1fr 1fr" : "1fr", gap: 18 }}>
        {items.map((item, idx) => {
          const cColor = resolveTone(item.tone || scene.tone, palette);
          const p = safeAnim(localFrame, idx * 4, idx * 4 + 10, "out");
          return (
            <div key={idx} style={{ background: palette.cardBg, border: `2px solid ${cColor}55`, borderRadius: 24, padding: inSideCard || compact ? "20px 16px" : "28px 22px", display: "flex", flexDirection: "column", alignItems: "center", gap: 12, textAlign: "center", opacity: Math.max(0.85, p), transform: `scale(${range(p, 0.96, 1)})`, boxSizing: "border-box" }}>
              <div style={{ width: inSideCard ? 56 : 66, height: inSideCard ? 56 : 66, borderRadius: 16, background: `${cColor}20`, display: "flex", alignItems: "center", justifyContent: "center" }}><SmartTechIcon name={item.icon || "layer"} textHint={item.title} color={cColor} size={inSideCard ? 32 : 38} /></div>
              <div style={{ fontSize: inSideCard ? 25 : 30, fontWeight: 900, color: palette.text, lineHeight: 1.28 }}><MixedText text={item.title || ""} accentLatin={cColor} /></div>
              {item.subtitle && <div style={{ fontSize: inSideCard ? 19 : 23, fontWeight: 700, color: "#cbd5e1" }}><MixedText text={item.subtitle} accentLatin={cColor} /></div>}
            </div>
          );
        })}
      </div>
      <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} isWide={isWide} />
    </div>
  );
};
