import React from "react";
import { Img, staticFile } from "remotion";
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
  layout?: "full" | "pip" | "split" | "full_graphic";
  template?:
    | "compare"
    | "status_focus"
    | "steps_flow"
    | "concept_grid"
    | "code_terminal"
    | "architecture_flow"
    | "stat_hero"
    | "image_showcase";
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
  cards?: StudioCardItem[];
  elements?: string[];
  footer_note?: string;
  faceAnchor?: { x: number; y: number };
}

export interface StudioSceneProps {
  scene: StudioSceneData;
  localFrame: number;
  sceneFrames: number;
  fps: number;
  palette: DynamicPalette;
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

const isLatinStart = (s: string) => /^[A-Za-z0-9\+\-\$>\/]/.test(s.trim());

const HeaderBar: React.FC<{
  title?: string;
  icon?: string;
  color: string;
  palette: DynamicPalette;
  compact: boolean;
}> = ({ title, icon, color, palette, compact }) => {
  if (!title) return null;
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: compact ? 16 : 20,
        width: "100%",
        boxSizing: "border-box",
      }}
    >
      <div
        style={{
          width: compact ? 64 : 76,
          height: compact ? 64 : 76,
          borderRadius: compact ? 18 : 22,
          background: `${color}22`,
          border: `2px solid ${color}66`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexShrink: 0,
        }}
      >
        <TechIcon name={icon || "layer"} color={color} size={compact ? 36 : 44} />
      </div>
      <div
        style={{
          fontSize: compact ? 42 : 50,
          fontWeight: 900,
          color: palette.text,
          lineHeight: 1.25,
          textAlign: "center",
        }}
      >
        <MixedText text={title} accentLatin={color} />
      </div>
    </div>
  );
};

const FooterBanner: React.FC<{
  text?: string;
  color: string;
  palette: DynamicPalette;
  compact: boolean;
  highlight?: boolean;
  opacity?: number;
}> = ({ text, color, palette, compact, highlight = false, opacity = 1 }) => {
  if (!text) return null;
  return (
    <div
      style={{
        width: "100%",
        background: highlight ? `${color}1a` : palette.cardBg,
        border: `2px solid ${highlight ? `${color}70` : palette.cardBorder}`,
        borderRadius: 22,
        padding: compact ? "18px 26px" : "24px 32px",
        fontSize: compact ? 30 : 34,
        fontWeight: highlight ? 900 : 800,
        color: palette.text,
        textAlign: "center",
        opacity,
        boxSizing: "border-box",
      }}
    >
      <MixedText text={text} accentLatin={color} />
    </div>
  );
};

const CODE_KEYWORDS = new Set([
  "docker", "kubectl", "aws", "git", "sudo", "curl", "python", "python3", "npm", "npx",
  "ssh", "systemctl", "SELECT", "FROM", "WHERE", "INSERT", "def", "class", "const", "let",
  "return", "import", "export", "async", "await", "if", "else", "for", "while", "run", "build",
]);

const renderCodeLine = (line: string, accent: string, accent2: string, textColor: string) => {
  const trimmed = line.trim();
  if (trimmed.startsWith("#") || trimmed.startsWith("//")) {
    return <span style={{ color: "#8b949e" }}>{line}</span>;
  }
  const tokens = line.split(/(\s+)/);
  return tokens.map((tok, idx) => {
    if (!tok) return null;
    if (tok === "$" || tok === ">" || tok === "->" || tok === "|") {
      return <span key={idx} style={{ color: accent2, fontWeight: 900 }}>{tok}</span>;
    }
    if (tok.startsWith("--") || tok.startsWith("-")) {
      return <span key={idx} style={{ color: "#fbbf24" }}>{tok}</span>;
    }
    if (CODE_KEYWORDS.has(tok) || CODE_KEYWORDS.has(tok.toLowerCase())) {
      return <span key={idx} style={{ color: accent, fontWeight: 800 }}>{tok}</span>;
    }
    if (/^["'`].*["'`]$/.test(tok)) {
      return <span key={idx} style={{ color: "#a5d6ff" }}>{tok}</span>;
    }
    return <span key={idx} style={{ color: textColor }}>{tok}</span>;
  });
};

export const StudioScene: React.FC<StudioSceneProps> = ({
  scene,
  localFrame,
  sceneFrames,
  palette,
}) => {
  const compact = scene.layout === "split";
  const isFullGraphic = scene.layout === "full_graphic";
  const toneColor = resolveTone(scene.tone, palette);

  // Instant readable entrance: reaches opacity 1 within 6 frames
  const enter = anim(localFrame, 0, 6, "out");
  const midEnd = Math.max(22, Math.round(sceneFrames * 0.58));
  const lateStart = Math.max(10, Math.round(sceneFrames * 0.34));
  const lateEnd = Math.max(lateStart + 12, Math.round(sceneFrames * 0.72));

  const cards: StudioCardItem[] = Array.isArray(scene.cards) ? scene.cards.filter(Boolean) : [];
  const elements: string[] = Array.isArray(scene.elements) ? scene.elements.filter(Boolean) : [];
  const codeLines: string[] = Array.isArray(scene.code_lines) ? scene.code_lines.filter(Boolean) : [];

  const template =
    scene.template ||
    (scene.image
      ? "image_showcase"
      : codeLines.length > 0
        ? "code_terminal"
      : scene.stat_value
        ? "stat_hero"
        : cards.length === 2
          ? "compare"
          : scene.gauge_label
            ? "status_focus"
            : "concept_grid");

  const wrapStyle: React.CSSProperties = {
    width: "100%",
    maxHeight: compact ? 840 : isFullGraphic ? 1380 : 1060,
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: compact ? 22 : isFullGraphic ? 32 : 26,
    fontFamily: ARABIC_FONT,
    opacity: enter,
    transform: `translateY(${range(enter, 10, 0)}px)`,
    boxSizing: "border-box",
  };

  // 0) IMAGE_SHOWCASE (Screenshots / Architecture Diagrams / AWS Console)
  if (template === "image_showcase" && scene.image) {
    const zoomT = anim(localFrame, 0, Math.max(24, sceneFrames), "inOut");
    const imgH = compact ? 520 : isFullGraphic ? 920 : 680;
    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} />

        <div
          style={{
            width: "100%",
            background: "#0b101b",
            border: `2px solid ${toneColor}66`,
            borderRadius: 28,
            overflow: "hidden",
            boxShadow: "0 24px 56px rgba(0,0,0,0.48)",
            boxSizing: "border-box",
          }}
        >
          {scene.subtitle && (
            <div
              dir="ltr"
              style={{
                background: "#161d2e",
                padding: "14px 22px",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                borderBottom: `1px solid ${palette.cardBorder}`,
              }}
            >
              <div style={{ display: "flex", gap: 9 }}>
                <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#f87171", display: "inline-block" }} />
                <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#fbbf24", display: "inline-block" }} />
                <span style={{ width: 14, height: 14, borderRadius: "50%", background: "#34d399", display: "inline-block" }} />
              </div>
              <div style={{ fontFamily: LATIN_FONT, fontSize: 22, fontWeight: 700, color: palette.muted }}>
                {scene.subtitle}
              </div>
              <div style={{ width: 54 }} />
            </div>
          )}

          <div
            style={{
              width: "100%",
              height: imgH,
              overflow: "hidden",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              background: "#070b14",
              padding: 14,
              boxSizing: "border-box",
            }}
          >
            <Img
              src={staticFile(scene.image)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "contain",
                borderRadius: 16,
                transform: `scale(${range(zoomT, 1.0, 1.05)})`,
              }}
            />
          </div>
        </div>

        <FooterBanner text={scene.image_caption || scene.footer_note} color={toneColor} palette={palette} compact={compact} highlight />
      </div>
    );
  }

  // 1) COMPARE
  if (template === "compare") {
    const pair: StudioCardItem[] =
      cards.length >= 2
        ? cards.slice(0, 2)
        : [
            { title: elements[0] || scene.title || "الحالة الأولى", badge: "", icon: "zap", tone: "positive", level: 0.9 },
            { title: elements[1] || "الحالة الثانية", badge: "", icon: "chart", tone: "negative", level: 0.3 },
          ];

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} />
        <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 22, alignItems: "stretch" }}>
          {pair.map((card, idx) => {
            const cColor = resolveTone(card.tone, palette);
            const targetLevel = clamp01(card.level, idx === 0 ? 0.88 : 0.32);
            const barT = anim(localFrame, idx === 0 ? 2 : 8, idx === 0 ? 20 : midEnd, "out");
            const badgeT = anim(localFrame, idx === 0 ? 2 : 10, idx === 0 ? 12 : 20, "out");
            const badgeIsLatin = isLatinStart(card.badge || "");

            return (
              <div
                key={idx}
                style={{
                  background: palette.cardBg,
                  border: `2px solid ${cColor}66`,
                  borderRadius: 30,
                  padding: compact ? "28px 24px" : "38px 28px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: compact ? 20 : 26,
                  boxShadow: "0 20px 44px rgba(0,0,0,0.38)",
                  minHeight: compact ? 410 : 490,
                  boxSizing: "border-box",
                }}
              >
                <div
                  style={{
                    width: compact ? 74 : 88,
                    height: compact ? 74 : 88,
                    borderRadius: 22,
                    background: `${cColor}20`,
                    border: `2px solid ${cColor}55`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <TechIcon name={card.icon || (idx === 0 ? "wifi" : "video")} color={cColor} size={compact ? 42 : 50} />
                </div>

                <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: 10 }}>
                  <div style={{ fontSize: compact ? 34 : 40, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
                    <MixedText text={card.title || ""} accentLatin={cColor} />
                  </div>
                  {card.subtitle && (
                    <div style={{ fontSize: 28, fontWeight: 700, color: palette.muted, lineHeight: 1.35 }}>
                      <MixedText text={card.subtitle} accentLatin={cColor} />
                    </div>
                  )}
                </div>

                <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 14, alignItems: "center" }}>
                  <div style={{ width: "100%", height: 20, borderRadius: 10, background: palette.subBg, border: `1px solid ${palette.cardBorder}`, overflow: "hidden" }}>
                    <div style={{ width: `${Math.max(8, targetLevel * barT * 100)}%`, height: "100%", borderRadius: 10, background: cColor }} />
                  </div>
                  {card.badge && (
                    <div
                      dir={badgeIsLatin ? "ltr" : "rtl"}
                      style={{
                        fontFamily: badgeIsLatin ? LATIN_FONT : ARABIC_FONT,
                        fontSize: 28,
                        fontWeight: 900,
                        color: cColor,
                        background: `${cColor}1f`,
                        border: `2px solid ${cColor}66`,
                        padding: "10px 24px",
                        borderRadius: 999,
                        opacity: badgeT,
                      }}
                    >
                      {card.badge}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} />
      </div>
    );
  }

  // 2) CODE_TERMINAL (New!)
  if (template === "code_terminal") {
    const lines = (codeLines.length > 0 ? codeLines : elements.length > 0 ? elements : ["$ echo 'ready'"]).slice(0, 7);
    const stepPerLine = Math.max(5, Math.floor((sceneFrames * 0.65) / Math.max(1, lines.length)));

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "code"} color={toneColor} palette={palette} compact={compact} />

        <div
          dir="ltr"
          style={{
            width: "100%",
            background: "#0b101b",
            border: `2px solid ${toneColor}55`,
            borderRadius: 28,
            overflow: "hidden",
            boxShadow: "0 24px 56px rgba(0,0,0,0.5)",
            boxSizing: "border-box",
          }}
        >
          {/* Terminal Chrome Bar */}
          <div
            style={{
              background: "#161d2e",
              padding: "16px 24px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              borderBottom: `1px solid ${palette.cardBorder}`,
            }}
          >
            <div style={{ display: "flex", gap: 10 }}>
              <span style={{ width: 16, height: 16, borderRadius: "50%", background: "#f87171", display: "inline-block" }} />
              <span style={{ width: 16, height: 16, borderRadius: "50%", background: "#fbbf24", display: "inline-block" }} />
              <span style={{ width: 16, height: 16, borderRadius: "50%", background: "#34d399", display: "inline-block" }} />
            </div>
            <div style={{ fontFamily: MONO_FONT, fontSize: 24, fontWeight: 700, color: palette.muted }}>
              {scene.subtitle || "terminal"}
            </div>
            <div style={{ width: 64 }} />
          </div>

          {/* Animated Code Lines */}
          <div
            style={{
              padding: compact ? "24px 28px" : "34px 34px",
              display: "flex",
              flexDirection: "column",
              gap: compact ? 14 : 18,
              fontFamily: MONO_FONT,
              fontSize: compact ? 28 : 30,
              fontWeight: 700,
              lineHeight: 1.45,
              textAlign: "left",
            }}
          >
            {lines.map((ln, idx) => {
              const startF = idx === 0 ? 0 : idx * stepPerLine;
              const lineP = anim(localFrame, startF, startF + Math.max(6, Math.min(16, stepPerLine)), "out");
              const charsToShow = Math.max(idx === 0 ? 4 : 0, Math.round(ln.length * lineP));
              const shown = ln.slice(0, charsToShow);
              const isActive = localFrame >= startF && localFrame < startF + stepPerLine + 8;

              return (
                <div
                  key={idx}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: 16,
                    opacity: idx === 0 ? 1 : lineP > 0.02 ? 1 : 0.15,
                    background: isActive ? `${toneColor}16` : "transparent",
                    borderRadius: 12,
                    padding: "6px 12px",
                  }}
                >
                  <span style={{ color: "#475569", userSelect: "none", minWidth: 28 }}>{idx + 1}</span>
                  <div style={{ flex: 1, wordBreak: "break-word" }}>
                    {renderCodeLine(shown, toneColor, palette.accent2, "#f8fafc")}
                    {isActive && lineP < 0.99 && (
                      <span style={{ display: "inline-block", width: 12, height: 28, background: toneColor, marginLeft: 4, verticalAlign: "middle" }} />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} highlight />
      </div>
    );
  }

  // 3) ARCHITECTURE_FLOW (New!)
  if (template === "architecture_flow") {
    const nodes: StudioCardItem[] =
      cards.length >= 2
        ? cards.slice(0, 4)
        : (elements.length >= 2 ? elements : ["Client", "Server", "Database"])
            .slice(0, 4)
            .map((el, i) => ({
              title: el,
              icon: i === 0 ? "net" : i === 1 ? "server" : "db",
              tone: i === 0 ? "accent" : i === 1 ? "positive" : "warning",
            }));

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "cloud"} color={toneColor} palette={palette} compact={compact} />

        <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 0 }}>
          {nodes.map((node, idx) => {
            const nColor = resolveTone(node.tone || scene.tone, palette);
            const nodeP = anim(localFrame, idx * 5, idx * 5 + 10, "out");
            const linkP = anim(localFrame, idx * 8 + 4, Math.min(sceneFrames - 4, idx * 8 + 26), "out");
            const badgeIsLatin = isLatinStart(node.badge || "");
            const connH = compact ? 36 : 48;

            return (
              <React.Fragment key={idx}>
                <div
                  style={{
                    width: "100%",
                    background: palette.cardBg,
                    border: `2px solid ${nColor}77`,
                    borderRadius: 26,
                    padding: compact ? "20px 26px" : "28px 34px",
                    display: "flex",
                    alignItems: "center",
                    gap: 22,
                    boxShadow: `0 14px 34px rgba(0,0,0,0.34)`,
                    opacity: Math.max(idx === 0 ? 1 : 0.35, nodeP),
                    transform: `translateY(${range(nodeP, 10, 0)}px)`,
                    boxSizing: "border-box",
                  }}
                >
                  <div
                    style={{
                      width: compact ? 64 : 74,
                      height: compact ? 64 : 74,
                      borderRadius: 20,
                      background: `${nColor}22`,
                      border: `2px solid ${nColor}`,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    <TechIcon name={node.icon || "server"} color={nColor} size={compact ? 36 : 42} />
                  </div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: compact ? 32 : 38, fontWeight: 900, color: palette.text, lineHeight: 1.25 }}>
                      <MixedText text={node.title || ""} accentLatin={nColor} />
                    </div>
                    {node.subtitle && (
                      <div style={{ fontSize: 28, fontWeight: 700, color: palette.muted, marginTop: 4 }}>
                        <MixedText text={node.subtitle} accentLatin={nColor} />
                      </div>
                    )}
                  </div>
                  {node.badge && (
                    <div
                      dir={badgeIsLatin ? "ltr" : "rtl"}
                      style={{
                        fontFamily: badgeIsLatin ? LATIN_FONT : ARABIC_FONT,
                        fontSize: 28,
                        fontWeight: 900,
                        color: nColor,
                        background: `${nColor}20`,
                        border: `1.5px solid ${nColor}66`,
                        padding: "8px 20px",
                        borderRadius: 16,
                      }}
                    >
                      {node.badge}
                    </div>
                  )}
                </div>

                {idx < nodes.length - 1 && (
                  <svg width="64" height={connH} viewBox={`0 0 64 ${connH}`} style={{ display: "block" }}>
                    <line
                      x1="32"
                      y1="2"
                      x2="32"
                      y2={connH - 8}
                      stroke={`${nColor}44`}
                      strokeWidth="4"
                      strokeDasharray="6 6"
                    />
                    <path
                      d={`M 32 2 L 32 ${connH - 8}`}
                      fill="none"
                      stroke={nColor}
                      strokeWidth="4"
                      strokeLinecap="round"
                      pathLength={1}
                      strokeDasharray={1}
                      strokeDashoffset={1 - linkP}
                    />
                    <circle cx="32" cy={range(linkP, 6, connH - 12)} r="6" fill={nColor} opacity={linkP > 0.05 ? 1 : 0} />
                    <path
                      d={`M 22 ${connH - 15} L 32 ${connH - 4} L 42 ${connH - 15}`}
                      fill="none"
                      stroke={nColor}
                      strokeWidth="4"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      opacity={linkP}
                    />
                  </svg>
                )}
              </React.Fragment>
            );
          })}
        </div>

        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} />
      </div>
    );
  }

  // 4) STAT_HERO (New!)
  if (template === "stat_hero") {
    const rawStat = String(scene.stat_value || scene.gauge_label || "").trim();
    const numMatch = rawStat.match(/^(\d+(?:\.\d+)?)(.*)$/);
    const statT = anim(localFrame, 2, Math.min(34, midEnd), "out");

    let displayStat = rawStat;
    if (numMatch) {
      const targetNum = parseFloat(numMatch[1]);
      const decimals = numMatch[1].includes(".") ? numMatch[1].split(".")[1].length : 0;
      const suffix = numMatch[2] || "";
      displayStat = `${(targetNum * statT).toFixed(decimals)}${suffix}`;
    }

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "chart"} color={toneColor} palette={palette} compact={compact} />

        <div
          style={{
            width: "100%",
            background: palette.cardBg,
            border: `2px solid ${toneColor}66`,
            borderRadius: 34,
            padding: compact ? "34px 32px" : "52px 42px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: compact ? 20 : 28,
            boxShadow: "0 24px 56px rgba(0,0,0,0.44)",
            boxSizing: "border-box",
          }}
        >
          <div
            dir="ltr"
            style={{
              fontFamily: LATIN_FONT,
              fontSize: compact ? 92 : 118,
              fontWeight: 900,
              color: toneColor,
              lineHeight: 1.05,
              transform: `scale(${range(anim(localFrame, 0, 12, "out"), 0.88, 1)})`,
            }}
          >
            {displayStat || "—"}
          </div>

          {(scene.stat_unit || scene.subtitle) && (
            <div style={{ fontSize: compact ? 34 : 40, fontWeight: 900, color: palette.text, textAlign: "center" }}>
              <MixedText text={scene.stat_unit || scene.subtitle || ""} accentLatin={toneColor} />
            </div>
          )}

          <div style={{ width: "100%", height: 14, borderRadius: 7, background: palette.subBg, overflow: "hidden" }}>
            <div style={{ width: `${Math.max(10, statT * 100)}%`, height: "100%", borderRadius: 7, background: toneColor }} />
          </div>

          {elements.length > 0 && (
            <div style={{ width: "100%", display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 14 }}>
              {elements.slice(0, 3).map((el, i) => (
                <div
                  key={i}
                  style={{
                    background: palette.subBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 20,
                    padding: "14px 24px",
                    fontSize: 30,
                    fontWeight: 800,
                    color: palette.text,
                  }}
                >
                  <MixedText text={el} accentLatin={toneColor} />
                </div>
              ))}
            </div>
          )}
        </div>

        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} highlight opacity={Math.max(0.85, anim(localFrame, lateStart, lateEnd, "out"))} />
      </div>
    );
  }

  // 5) STATUS_FOCUS
  if (template === "status_focus") {
    const gaugeTarget = clamp01(scene.gauge_level, 0.5);
    const gaugeT = anim(localFrame, 2, midEnd, "out");
    const noteT = anim(localFrame, 4, 16, "out");
    const footT = anim(localFrame, lateStart, lateEnd, "out");
    const gaugeSize = compact ? 215 : isFullGraphic ? 270 : 240;

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "shield"} color={toneColor} palette={palette} compact={compact} />

        <div
          style={{
            width: "100%",
            background: palette.cardBg,
            border: `2px solid ${toneColor}55`,
            borderRadius: 34,
            padding: compact ? "28px 30px" : "44px 38px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: compact ? 22 : 32,
            boxShadow: "0 24px 56px rgba(0,0,0,0.42)",
            boxSizing: "border-box",
          }}
        >
          {scene.subtitle && (
            <div style={{ fontSize: compact ? 34 : 40, fontWeight: 900, color: palette.text, textAlign: "center", lineHeight: 1.3 }}>
              <MixedText text={scene.subtitle} accentLatin={toneColor} />
            </div>
          )}

          {scene.gauge_label ? (
            <RadialGauge
              progress={gaugeTarget * gaugeT}
              valueLabel={scene.gauge_label}
              caption={scene.gauge_caption || ""}
              color={toneColor}
              textColor={palette.text}
              size={gaugeSize}
            />
          ) : (
            <div
              style={{
                width: 146,
                height: 146,
                borderRadius: "50%",
                background: `${toneColor}20`,
                border: `4px solid ${toneColor}`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <TechIcon name={scene.icon || "zap"} color={toneColor} size={72} />
            </div>
          )}

          {elements.length > 0 && (
            <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 14, opacity: noteT, transform: `translateY(${range(noteT, 10, 0)}px)` }}>
              {elements.slice(0, 3).map((el, i) => (
                <div
                  key={i}
                  style={{
                    background: palette.subBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 22,
                    padding: compact ? "16px 24px" : "22px 28px",
                    fontSize: compact ? 30 : 34,
                    fontWeight: 800,
                    color: palette.text,
                    textAlign: "center",
                    lineHeight: 1.35,
                  }}
                >
                  <MixedText text={el} accentLatin={toneColor} />
                </div>
              ))}
            </div>
          )}

          <div style={{ width: "100%", height: 14, borderRadius: 7, background: palette.subBg, overflow: "hidden" }}>
            <div style={{ width: `${Math.max(6, gaugeTarget * gaugeT * 100)}%`, height: "100%", borderRadius: 7, background: toneColor }} />
          </div>
        </div>

        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} highlight opacity={Math.max(0.85, footT)} />
      </div>
    );
  }

  // 6) STEPS_FLOW
  if (template === "steps_flow") {
    const steps: StudioCardItem[] =
      cards.length > 0
        ? cards.slice(0, 4)
        : elements.slice(0, 4).map((el) => ({ title: el, icon: "layer", tone: scene.tone || "accent" }));

    return (
      <div dir="rtl" style={wrapStyle}>
        <HeaderBar title={scene.title} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} />

        <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 0 }}>
          {steps.map((st, idx) => {
            const cColor = resolveTone(st.tone || scene.tone, palette);
            const p = anim(localFrame, idx * 5, idx * 5 + 10, "out");
            const arrowP = anim(localFrame, idx * 7 + 5, idx * 7 + 18, "out");
            const badgeIsLatin = isLatinStart(st.badge || "");

            return (
              <React.Fragment key={idx}>
                <div
                  style={{
                    width: "100%",
                    background: palette.cardBg,
                    border: `2px solid ${cColor}66`,
                    borderRadius: 26,
                    padding: compact ? "20px 26px" : "28px 32px",
                    display: "flex",
                    alignItems: "center",
                    gap: 20,
                    opacity: Math.max(idx === 0 ? 1 : 0.3, p),
                    transform: `translateY(${range(p, 10, 0)}px)`,
                    boxSizing: "border-box",
                  }}
                >
                  <div
                    dir="ltr"
                    style={{
                      width: 62,
                      height: 62,
                      borderRadius: 18,
                      background: `${cColor}24`,
                      border: `2px solid ${cColor}`,
                      fontFamily: LATIN_FONT,
                      fontSize: 32,
                      fontWeight: 900,
                      color: cColor,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    {idx + 1}
                  </div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: compact ? 32 : 36, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
                      <MixedText text={st.title || ""} accentLatin={cColor} />
                    </div>
                    {st.subtitle && (
                      <div style={{ fontSize: 28, fontWeight: 700, color: palette.muted, marginTop: 4 }}>
                        <MixedText text={st.subtitle} accentLatin={cColor} />
                      </div>
                    )}
                  </div>
                  {st.badge && (
                    <div
                      dir={badgeIsLatin ? "ltr" : "rtl"}
                      style={{
                        fontFamily: badgeIsLatin ? LATIN_FONT : ARABIC_FONT,
                        fontSize: 28,
                        fontWeight: 800,
                        color: cColor,
                        background: `${cColor}1f`,
                        padding: "8px 20px",
                        borderRadius: 16,
                      }}
                    >
                      {st.badge}
                    </div>
                  )}
                </div>

                {idx < steps.length - 1 && (
                  <svg width="40" height={compact ? 32 : 44} viewBox="0 0 40 44" style={{ display: "block" }}>
                    <path
                      d="M 20 2 L 20 36"
                      fill="none"
                      stroke={cColor}
                      strokeWidth="4"
                      strokeLinecap="round"
                      pathLength={1}
                      strokeDasharray={1}
                      strokeDashoffset={1 - arrowP}
                    />
                    <path
                      d="M 10 27 L 20 38 L 30 27"
                      fill="none"
                      stroke={cColor}
                      strokeWidth="4"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      opacity={arrowP}
                    />
                  </svg>
                )}
              </React.Fragment>
            );
          })}
        </div>

        <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} />
      </div>
    );
  }

  // 7) CONCEPT_GRID (Default)
  const items: StudioCardItem[] =
    cards.length > 0
      ? cards.slice(0, 4)
      : elements.slice(0, 4).map((el) => ({ title: el, icon: scene.icon || "layer", tone: scene.tone || "accent" }));

  return (
    <div dir="rtl" style={wrapStyle}>
      <HeaderBar title={scene.title} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} />

      <div style={{ width: "100%", display: "grid", gridTemplateColumns: items.length >= 2 ? "1fr 1fr" : "1fr", gap: 22 }}>
        {items.map((item, idx) => {
          const cColor = resolveTone(item.tone || scene.tone, palette);
          const p = anim(localFrame, idx * 4, idx * 4 + 10, "out");
          return (
            <div
              key={idx}
              style={{
                background: palette.cardBg,
                border: `2px solid ${cColor}55`,
                borderRadius: 28,
                padding: compact ? "26px 22px" : "34px 26px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 16,
                textAlign: "center",
                opacity: Math.max(0.85, p),
                transform: `scale(${range(p, 0.96, 1)})`,
                boxSizing: "border-box",
              }}
            >
              <div style={{ width: 70, height: 70, borderRadius: 20, background: `${cColor}20`, display: "flex", alignItems: "center", justifyContent: "center" }}>
                <TechIcon name={item.icon || "layer"} color={cColor} size={40} />
              </div>
              <div style={{ fontSize: compact ? 32 : 36, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
                <MixedText text={item.title || ""} accentLatin={cColor} />
              </div>
              {item.subtitle && (
                <div style={{ fontSize: 28, fontWeight: 700, color: palette.muted }}>
                  <MixedText text={item.subtitle} accentLatin={cColor} />
                </div>
              )}
            </div>
          );
        })}
      </div>

      <FooterBanner text={scene.footer_note} color={toneColor} palette={palette} compact={compact} />
    </div>
  );
};
