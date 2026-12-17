import React from "react";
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
  template?: "compare" | "status_focus" | "steps_flow" | "concept_grid";
  title?: string;
  subtitle?: string;
  icon?: string;
  tone?: "positive" | "negative" | "warning" | "accent" | "neutral";
  gauge_label?: string;
  gauge_caption?: string;
  gauge_level?: number;
  cards?: StudioCardItem[];
  elements?: string[];
  footer_note?: string;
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

export const StudioScene: React.FC<StudioSceneProps> = ({
  scene,
  localFrame,
  sceneFrames,
  palette,
}) => {
  const compact = scene.layout === "split";
  const isFullGraphic = scene.layout === "full_graphic";
  const toneColor = resolveTone(scene.tone, palette);

  // Instant readable entrance: reaches opacity 1 within 8 frames (no blank stage!)
  const enter = anim(localFrame, 0, 8, "out");
  const midEnd = Math.max(24, Math.round(sceneFrames * 0.62));
  const lateStart = Math.max(12, Math.round(sceneFrames * 0.35));
  const lateEnd = Math.max(lateStart + 14, Math.round(sceneFrames * 0.72));
  const cards: StudioCardItem[] = Array.isArray(scene.cards) ? scene.cards.filter(Boolean) : [];
  const elements: string[] = Array.isArray(scene.elements) ? scene.elements.filter(Boolean) : [];
  const template = scene.template || (cards.length === 2 ? "compare" : scene.gauge_label ? "status_focus" : "concept_grid");

  const wrapStyle: React.CSSProperties = {
    width: "100%",
    maxHeight: compact ? 840 : isFullGraphic ? 1380 : 1060,
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: compact ? 24 : isFullGraphic ? 34 : 28,
    fontFamily: ARABIC_FONT,
    opacity: enter,
    transform: `translateY(${range(enter, 14, 0)}px)`,
    boxSizing: "border-box",
  };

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

        <div
          style={{
            width: "100%",
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 22,
            alignItems: "stretch",
          }}
        >
          {pair.map((card, idx) => {
            const cColor = resolveTone(card.tone, palette);
            const targetLevel = clamp01(card.level, idx === 0 ? 0.88 : 0.32);
            const barT = anim(localFrame, idx === 0 ? 4 : 10, idx === 0 ? 22 : midEnd, "out");
            const badgeT = anim(localFrame, idx === 0 ? 4 : 12, idx === 0 ? 14 : 24, "out");

            return (
              <div
                key={idx}
                style={{
                  background: palette.cardBg,
                  border: `2px solid ${cColor}66`,
                  borderRadius: 30,
                  padding: compact ? "30px 26px" : "40px 30px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: compact ? 22 : 28,
                  boxShadow: "0 20px 44px rgba(0,0,0,0.38)",
                  minHeight: compact ? 420 : 500,
                  boxSizing: "border-box",
                }}
              >
                <div
                  style={{
                    width: compact ? 78 : 92,
                    height: compact ? 78 : 92,
                    borderRadius: 24,
                    background: `${cColor}20`,
                    border: `2px solid ${cColor}55`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <TechIcon name={card.icon || (idx === 0 ? "wifi" : "video")} color={cColor} size={compact ? 44 : 52} />
                </div>

                <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: 10 }}>
                  <div style={{ fontSize: compact ? 36 : 42, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
                    <MixedText text={card.title || ""} accentLatin={cColor} />
                  </div>
                  {card.subtitle && (
                    <div style={{ fontSize: 28, fontWeight: 700, color: palette.muted, lineHeight: 1.35 }}>
                      <MixedText text={card.subtitle} accentLatin={cColor} />
                    </div>
                  )}
                </div>

                {/* Monotonic horizontal level indicator (zero modulo!) */}
                <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 14, alignItems: "center" }}>
                  <div
                    style={{
                      width: "100%",
                      height: 20,
                      borderRadius: 10,
                      background: palette.subBg,
                      border: `1px solid ${palette.cardBorder}`,
                      overflow: "hidden",
                    }}
                  >
                    <div
                      style={{
                        width: `${Math.max(8, targetLevel * barT * 100)}%`,
                        height: "100%",
                        borderRadius: 10,
                        background: cColor,
                      }}
                    />
                  </div>
                  {card.badge && (
                    <div
                      dir={/^[A-Za-z0-9]/.test(card.badge) ? "ltr" : "rtl"}
                      style={{
                        fontFamily: /^[A-Za-z0-9]/.test(card.badge) ? LATIN_FONT : ARABIC_FONT,
                        fontSize: 28,
                        fontWeight: 900,
                        color: cColor,
                        background: `${cColor}1f`,
                        border: `2px solid ${cColor}66`,
                        padding: "10px 26px",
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

        {scene.footer_note && (
          <div
            style={{
              width: "100%",
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 22,
              padding: compact ? "20px 28px" : "24px 34px",
              fontSize: 32,
              fontWeight: 800,
              color: palette.text,
              textAlign: "center",
              boxSizing: "border-box",
            }}
          >
            <MixedText text={scene.footer_note} accentLatin={toneColor} />
          </div>
        )}
      </div>
    );
  }

  if (template === "status_focus") {
    const gaugeTarget = clamp01(scene.gauge_level, 0.5);
    const gaugeT = anim(localFrame, 2, midEnd, "out");
    const noteT = anim(localFrame, 6, 20, "out");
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
            padding: compact ? "30px 32px" : "46px 40px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: compact ? 24 : 34,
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
                width: 150,
                height: 150,
                borderRadius: "50%",
                background: `${toneColor}20`,
                border: `4px solid ${toneColor}`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <TechIcon name={scene.icon || "zap"} color={toneColor} size={74} />
            </div>
          )}

          {elements.length > 0 && (
            <div
              style={{
                width: "100%",
                display: "flex",
                flexDirection: "column",
                gap: 16,
                opacity: noteT,
                transform: `translateY(${range(noteT, 12, 0)}px)`,
              }}
            >
              {elements.slice(0, 3).map((el, i) => (
                <div
                  key={i}
                  style={{
                    background: palette.subBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 22,
                    padding: compact ? "18px 24px" : "24px 30px",
                    fontSize: compact ? 32 : 36,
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

          {/* Monotonic progress track (never resets backwards) */}
          <div style={{ width: "100%", height: 14, borderRadius: 7, background: palette.subBg, overflow: "hidden" }}>
            <div
              style={{
                width: `${Math.max(6, gaugeTarget * gaugeT * 100)}%`,
                height: "100%",
                borderRadius: 7,
                background: toneColor,
              }}
            />
          </div>
        </div>

        {scene.footer_note && (
          <div
            style={{
              width: "100%",
              background: `${toneColor}1a`,
              border: `2px solid ${toneColor}70`,
              borderRadius: 24,
              padding: compact ? "20px 28px" : "26px 34px",
              fontSize: compact ? 32 : 36,
              fontWeight: 900,
              color: palette.text,
              textAlign: "center",
              opacity: Math.max(0.85, footT),
              boxSizing: "border-box",
            }}
          >
            <MixedText text={scene.footer_note} accentLatin={toneColor} />
          </div>
        )}
      </div>
    );
  }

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
            const p = anim(localFrame, idx * 6, idx * 6 + 12, "out");
            const arrowP = anim(localFrame, idx * 8 + 6, idx * 8 + 20, "out");
            return (
              <React.Fragment key={idx}>
                <div
                  style={{
                    width: "100%",
                    background: palette.cardBg,
                    border: `2px solid ${cColor}66`,
                    borderRadius: 26,
                    padding: compact ? "22px 28px" : "30px 34px",
                    display: "flex",
                    alignItems: "center",
                    gap: 22,
                    opacity: Math.max(idx === 0 ? 1 : 0.25, p),
                    transform: `translateY(${range(p, 12, 0)}px)`,
                    boxSizing: "border-box",
                  }}
                >
                  <div
                    dir="ltr"
                    style={{
                      width: 64,
                      height: 64,
                      borderRadius: 18,
                      background: `${cColor}24`,
                      border: `2px solid ${cColor}`,
                      fontFamily: LATIN_FONT,
                      fontSize: 34,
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
                    <div style={{ fontSize: compact ? 32 : 38, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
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
                      dir={/^[A-Za-z0-9]/.test(st.badge) ? "ltr" : "rtl"}
                      style={{
                        fontFamily: /^[A-Za-z0-9]/.test(st.badge) ? LATIN_FONT : ARABIC_FONT,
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
                  <svg width="40" height={compact ? 34 : 46} viewBox="0 0 40 46" style={{ display: "block" }}>
                    <path
                      d="M 20 2 L 20 38"
                      fill="none"
                      stroke={cColor}
                      strokeWidth="4"
                      strokeLinecap="round"
                      pathLength={1}
                      strokeDasharray={1}
                      strokeDashoffset={1 - arrowP}
                    />
                    <path
                      d="M 10 29 L 20 40 L 30 29"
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

        {scene.footer_note && (
          <div
            style={{
              width: "100%",
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 22,
              padding: "20px 28px",
              fontSize: 32,
              fontWeight: 800,
              color: palette.text,
              textAlign: "center",
              boxSizing: "border-box",
            }}
          >
            <MixedText text={scene.footer_note} accentLatin={toneColor} />
          </div>
        )}
      </div>
    );
  }

  // Default: concept_grid
  const items: StudioCardItem[] =
    cards.length > 0
      ? cards.slice(0, 4)
      : elements.slice(0, 4).map((el) => ({ title: el, icon: scene.icon || "layer", tone: scene.tone || "accent" }));

  return (
    <div dir="rtl" style={wrapStyle}>
      <HeaderBar title={scene.title} icon={scene.icon || "layer"} color={toneColor} palette={palette} compact={compact} />

      <div
        style={{
          width: "100%",
          display: "grid",
          gridTemplateColumns: items.length >= 2 ? "1fr 1fr" : "1fr",
          gap: 22,
        }}
      >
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
                padding: compact ? "28px 24px" : "36px 28px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 18,
                textAlign: "center",
                opacity: Math.max(0.8, p),
                transform: `scale(${range(p, 0.96, 1)})`,
                boxSizing: "border-box",
              }}
            >
              <div
                style={{
                  width: 72,
                  height: 72,
                  borderRadius: 20,
                  background: `${cColor}20`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <TechIcon name={item.icon || "layer"} color={cColor} size={42} />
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

      {scene.footer_note && (
        <div
          style={{
            width: "100%",
            background: palette.cardBg,
            border: `2px solid ${palette.cardBorder}`,
            borderRadius: 22,
            padding: "20px 28px",
            fontSize: 32,
            fontWeight: 800,
            color: palette.text,
            textAlign: "center",
            boxSizing: "border-box",
          }}
        >
          <MixedText text={scene.footer_note} accentLatin={toneColor} />
        </div>
      )}
    </div>
  );
};
