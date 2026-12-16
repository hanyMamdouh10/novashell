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

export interface GeneratedSceneProps {
  scene: any;
  localFrame: number;
  sceneFrames: number;
  fps: number;
  palette: DynamicPalette;
}

export const GeneratedScene: React.FC<GeneratedSceneProps> = ({
  scene,
  localFrame,
  sceneFrames,
  fps,
  palette,
}) => {
  const tIn = anim(localFrame, 0, 15, "out");
  const tPulse = Math.sin(localFrame * 0.15) * 0.05 + 0.95;

  switch (scene.id) {
    case "s1": {
      // المشهد الأول: سرعة الإنترنت والجودة العالية 4K
      const progressAnim = anim(localFrame, 2, 25, "inOut");
      const currentRes = Math.round(range(progressAnim, 720, 3840));
      const speedGbps = (range(progressAnim, 0.5, 1.2)).toFixed(1);

      return (
        <div
          dir="rtl"
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "50px 60px",
            fontFamily: ARABIC_FONT,
            opacity: tIn,
            transform: `scale(${0.96 + tIn * 0.04})`,
            boxSizing: "border-box",
          }}
        >
          {/* Header Title */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 32,
              padding: "36px 44px",
              boxShadow: "0 25px 50px rgba(0,0,0,0.5)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
              <div
                style={{
                  background: palette.accentSoft,
                  padding: 20,
                  borderRadius: 24,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <TechIcon name="wifi" color={palette.accent} size={56} />
              </div>
              <div>
                <div style={{ color: palette.muted, fontSize: 28, fontWeight: 700, marginBottom: 6 }}>
                  {scene.title}
                </div>
                <div style={{ color: palette.text, fontSize: 48, fontWeight: 900 }}>
                  <MixedText text="نت سريع وأعلى Quality" accentLatin={palette.accent} />
                </div>
              </div>
            </div>
            <div
              style={{
                background: palette.accent2,
                color: "#fff",
                padding: "14px 28px",
                borderRadius: 20,
                fontSize: 32,
                fontWeight: 900,
                fontFamily: LATIN_FONT,
              }}
            >
              {speedGbps} GB/s
            </div>
          </div>

          {/* Central Visual & Radial Gauge */}
          <div
            style={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 40,
              margin: "30px 0",
              background: palette.subBg,
              borderRadius: 36,
              border: `2px solid ${palette.cardBorder}`,
              position: "relative",
              overflow: "hidden",
            }}
          >
            {/* Background glowing grid SVG */}
            <svg
              style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.2 }}
              xmlns="http://www.w3.org/2000/svg"
            >
              <defs>
                <pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse">
                  <path d="M 60 0 L 0 0 0 60" fill="none" stroke={palette.accent} strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="100%" height="100%" fill="url(#grid)" />
            </svg>

            <RadialGauge
              progress={progressAnim}
              valueLabel={`${currentRes >= 2160 ? "4K" : currentRes + "p"}`}
              caption="Ultra HD"
              color={palette.accent}
              textColor={palette.text}
              size={260}
            />

            {/* Live Data Stream Indicator */}
            <div
              style={{
                display: "flex",
                gap: 20,
                zIndex: 2,
              }}
            >
              {scene.elements.map((el: string, idx: number) => (
                <div
                  key={idx}
                  style={{
                    background: palette.cardBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 20,
                    padding: "16px 32px",
                    color: palette.text,
                    fontSize: 32,
                    fontWeight: 700,
                    boxShadow: "0 10px 30px rgba(0,0,0,0.3)",
                  }}
                >
                  <MixedText text={el} accentLatin={palette.accent} />
                </div>
              ))}
            </div>
          </div>

          {/* Bottom Progress Bar */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 24,
              padding: "24px 36px",
              display: "flex",
              flexDirection: "column",
              gap: 16,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", color: palette.muted, fontSize: 28, fontWeight: 700 }}>
              <span>معدل نقل البيانات (Bandwidth)</span>
              <span style={{ fontFamily: LATIN_FONT, color: palette.accent }}>{Math.round(progressAnim * 100)}%</span>
            </div>
            <div
              style={{
                width: "100%",
                height: 18,
                background: palette.subBg,
                borderRadius: 9,
                overflow: "hidden",
                position: "relative",
              }}
            >
              <div
                style={{
                  width: `${progressAnim * 100}%`,
                  height: "100%",
                  background: `linear-gradient(90deg, ${palette.accent}, ${palette.accent2})`,
                  borderRadius: 9,
                }}
              />
            </div>
          </div>
        </div>
      );
    }

    case "s2": {
      // المشهد الثاني: انخفاض الجودة وبطء الإنترنت
      const dropAnim = anim(localFrame, 2, 20, "out");
      const currentRes = Math.round(range(dropAnim, 1080, 360));
      const speedKbps = Math.round(range(dropAnim, 500, 48));

      return (
        <div
          dir="rtl"
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "50px 60px",
            fontFamily: ARABIC_FONT,
            opacity: tIn,
            transform: `scale(${0.96 + tIn * 0.04})`,
            boxSizing: "border-box",
          }}
        >
          {/* Header */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid #f85149`,
              borderRadius: 32,
              padding: "36px 44px",
              boxShadow: "0 25px 50px rgba(248,81,73,0.15)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
              <div
                style={{
                  background: "rgba(248,81,73,0.15)",
                  padding: 20,
                  borderRadius: 24,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <TechIcon name="chart" color="#f85149" size={56} />
              </div>
              <div>
                <div style={{ color: palette.muted, fontSize: 28, fontWeight: 700, marginBottom: 6 }}>
                  {scene.title}
                </div>
                <div style={{ color: palette.text, fontSize: 48, fontWeight: 900 }}>
                  <MixedText text="نت بطيء يقلل Quality" accentLatin="#f85149" />
                </div>
              </div>
            </div>
            <div
              style={{
                background: "#f85149",
                color: "#fff",
                padding: "14px 28px",
                borderRadius: 20,
                fontSize: 32,
                fontWeight: 900,
                fontFamily: LATIN_FONT,
              }}
            >
              {speedKbps} KB/s
            </div>
          </div>

          {/* Center Alert Visual */}
          <div
            style={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 40,
              margin: "30px 0",
              background: palette.subBg,
              borderRadius: 36,
              border: `2px solid ${palette.cardBorder}`,
              position: "relative",
              overflow: "hidden",
            }}
          >
            {/* Warning Glow Circle */}
            <div
              style={{
                width: 260,
                height: 260,
                borderRadius: "50%",
                background: "rgba(248,81,73,0.1)",
                border: "4px dashed #f85149",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                transform: `scale(${tPulse})`,
              }}
            >
              <div style={{ color: "#f85149", fontSize: 72, fontWeight: 900, fontFamily: LATIN_FONT }}>
                {currentRes}p
              </div>
              <div style={{ color: palette.muted, fontSize: 28, fontWeight: 700 }}>
                جودة منخفضة
              </div>
            </div>

            <div style={{ display: "flex", gap: 24, zIndex: 2 }}>
              {scene.elements.map((el: string, idx: number) => (
                <div
                  key={idx}
                  style={{
                    background: palette.cardBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 20,
                    padding: "18px 36px",
                    color: palette.text,
                    fontSize: 32,
                    fontWeight: 700,
                    boxShadow: "0 10px 30px rgba(0,0,0,0.3)",
                  }}
                >
                  <MixedText text={el} accentLatin="#f85149" />
                </div>
              ))}
            </div>
          </div>

          {/* Bottom Drop Indicator */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 24,
              padding: "24px 36px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span style={{ color: palette.muted, fontSize: 32, fontWeight: 700 }}>حالة الاتصال</span>
            <span
              style={{
                color: "#f85149",
                fontSize: 32,
                fontWeight: 900,
                fontFamily: LATIN_FONT,
                background: "rgba(248,81,73,0.15)",
                padding: "8px 24px",
                borderRadius: 16,
              }}
            >
              DROPPING FRAME RATE
            </span>
          </div>
        </div>
      );
    }

    case "s3": {
      // المشهد الثالث: رهان المنصات والجودة المنخفضة
      const barAnim = anim(localFrame, 3, 22, "out");

      return (
        <div
          dir="rtl"
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "50px 60px",
            fontFamily: ARABIC_FONT,
            opacity: tIn,
            transform: `scale(${0.96 + tIn * 0.04})`,
            boxSizing: "border-box",
          }}
        >
          {/* Header */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 32,
              padding: "36px 44px",
              boxShadow: "0 25px 50px rgba(0,0,0,0.5)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
              <div
                style={{
                  background: palette.accentSoft,
                  padding: 20,
                  borderRadius: 24,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <TechIcon name="server" color={palette.accent} size={56} />
              </div>
              <div>
                <div style={{ color: palette.muted, fontSize: 28, fontWeight: 700, marginBottom: 6 }}>
                  {scene.title}
                </div>
                <div style={{ color: palette.text, fontSize: 48, fontWeight: 900 }}>
                  <MixedText text="المنصات بتراهن على Quality أقل" accentLatin={palette.accent} />
                </div>
              </div>
            </div>
            <div
              style={{
                background: palette.accent,
                color: "#fff",
                padding: "14px 28px",
                borderRadius: 20,
                fontSize: 32,
                fontWeight: 900,
                fontFamily: LATIN_FONT,
              }}
            >
              STRATEGY
            </div>
          </div>

          {/* Center Graphic Dashboard */}
          <div
            style={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              gap: 36,
              margin: "30px 0",
              background: palette.subBg,
              borderRadius: 36,
              border: `2px solid ${palette.cardBorder}`,
              padding: "40px",
              position: "relative",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ color: palette.text, fontSize: 36, fontWeight: 900 }}>تحمل المستخدمين للجودة</span>
              <span style={{ color: palette.accent, fontSize: 36, fontWeight: 900, fontFamily: LATIN_FONT }}>
                {Math.round(barAnim * 85)}%
              </span>
            </div>

            {/* Custom SVG Growth/Decline Bars */}
            <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
              {[
                { label: "تحمل 4K", val: 0.35, color: palette.muted },
                { label: "تحمل 1080p", val: 0.65, color: palette.accent2 },
                { label: "قبول الجودة المنخفضة", val: barAnim * 0.95, color: palette.accent },
              ].map((item, i) => (
                <div key={i} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", color: palette.muted, fontSize: 30, fontWeight: 700 }}>
                    <span>{item.label}</span>
                    <span style={{ fontFamily: LATIN_FONT }}>{Math.round(item.val * 100)}%</span>
                  </div>
                  <div style={{ width: "100%", height: 24, background: palette.cardBg, borderRadius: 12, overflow: "hidden" }}>
                    <div
                      style={{
                        width: `${item.val * 100}%`,
                        height: "100%",
                        background: item.color,
                        borderRadius: 12,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>

            {/* Badges */}
            <div style={{ display: "flex", gap: 20, marginTop: 10 }}>
              {scene.elements.map((el: string, idx: number) => (
                <div
                  key={idx}
                  style={{
                    flex: 1,
                    background: palette.cardBg,
                    border: `2px solid ${palette.cardBorder}`,
                    borderRadius: 24,
                    padding: "24px",
                    textAlign: "center",
                    color: palette.text,
                    fontSize: 32,
                    fontWeight: 700,
                    boxShadow: "0 10px 30px rgba(0,0,0,0.3)",
                  }}
                >
                  <MixedText text={el} accentLatin={palette.accent} />
                </div>
              ))}
            </div>
          </div>

          {/* Footer Callout */}
          <div
            style={{
              background: palette.cardBg,
              border: `2px solid ${palette.cardBorder}`,
              borderRadius: 24,
              padding: "24px 36px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span style={{ color: palette.muted, fontSize: 32, fontWeight: 700 }}>تحليل سلوك المنصات الرقمية</span>
            <span style={{ color: palette.accent2, fontSize: 32, fontWeight: 900 }}>حفظ التكلفة والسرعة</span>
          </div>
        </div>
      );
    }

    default:
      return (
        <div
          dir="rtl"
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: palette.text,
            fontFamily: ARABIC_FONT,
            fontSize: 48,
            fontWeight: 900,
          }}
        >
          <MixedText text={scene.title || "مشهد جديد"} accentLatin={palette.accent} />
        </div>
      );
  }
};