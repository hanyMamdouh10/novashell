import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
} from "remotion";
import { ARABIC_FONT, LATIN_FONT, DynamicPalette, DEFAULT_PALETTE, anim, range, TechIcon } from "./motionKit";
import { GeneratedScene } from "./GeneratedScenes";

export interface WordItem {
  word: string;
  start: number;
  end: number;
}

export interface SceneItem {
  id?: string;
  layout?: "full" | "pip" | "split" | "full_graphic";
  zoom?: "in" | "out" | "none";
  start: number;
  end: number;
  title?: string;
  visual_concept?: string;
  elements?: string[];
  faceAnchor?: { x: number; y: number };
  [key: string]: any;
}

export interface OutroConfig {
  enabled?: boolean;
  durationSec?: number;
  headline?: string;
  subtext?: string;
  cta?: string;
}

export interface ReelProps {
  videoFile: string;
  bgmFile?: string;
  sfxFile?: string;
  fps?: number;
  brandHandle?: string;
  videoDurationFrames?: number;
  outro?: OutroConfig;
  sourceWidth?: number;
  sourceHeight?: number;
  faceAnchor?: { x: number; y: number };
  palette?: DynamicPalette;
  keywords?: string[];
  durationInFrames: number;
  showCaptions?: boolean;
  words: WordItem[];
  scenes: SceneItem[];
}

type LayoutMode = "full" | "pip" | "split" | "full_graphic";

const LAYOUT_BOX: Record<
  LayoutMode,
  {
    top: number;
    right: number;
    width: number;
    height: number;
    radius: number;
    border: number;
    bgOpacity: number;
    videoOpacity: number;
    targetFaceY: number;
    extraScale: number;
  }
> = {
  full: {
    top: 0, right: 0, width: 1080, height: 1920, radius: 0, border: 0,
    bgOpacity: 0, videoOpacity: 1, targetFaceY: 42, extraScale: 1.0,
  },
  pip: {
    top: 86, right: 64, width: 340, height: 340, radius: 170, border: 8,
    bgOpacity: 1, videoOpacity: 1, targetFaceY: 44, extraScale: 1.12,
  },
  split: {
    top: 1005, right: 54, width: 972, height: 625, radius: 34, border: 6,
    bgOpacity: 1, videoOpacity: 1, targetFaceY: 40, extraScale: 1.0,
  },
  full_graphic: {
    top: 120, right: 120, width: 240, height: 240, radius: 120, border: 6,
    bgOpacity: 1, videoOpacity: 0, targetFaceY: 42, extraScale: 1.2,
  },
};

const isLatinToken = (token: string) => /^[A-Za-z0-9\+\#\.\-_\/:%]+$/.test(token);

const computeObjectPosition = (
  boxW: number,
  boxH: number,
  srcW: number,
  srcH: number,
  faceX: number,
  faceY: number,
  targetFaceY: number
): string => {
  const srcAspect = Math.max(0.2, srcW / Math.max(1, srcH));
  const boxAspect = Math.max(0.2, boxW / Math.max(1, boxH));

  let posX = 50;
  let posY = 50;

  if (boxAspect > srcAspect + 0.02) {
    const scaledH = boxW / srcAspect;
    const overflowY = Math.max(1, scaledH - boxH);
    const rawY = (((faceY / 100) * scaledH - (targetFaceY / 100) * boxH) / overflowY) * 100;
    posY = Math.max(0, Math.min(100, rawY));
  } else if (srcAspect > boxAspect + 0.02) {
    const scaledW = boxH * srcAspect;
    const overflowX = Math.max(1, scaledW - boxW);
    const rawX = (((faceX / 100) * scaledW - 0.5 * boxW) / overflowX) * 100;
    posX = Math.max(0, Math.min(100, rawX));
  }

  return `${posX.toFixed(1)}% ${posY.toFixed(1)}%`;
};

const computeBgmVolume = (sec: number, words: WordItem[]): number => {
  if (!words || words.length === 0) return 0.1;
  let minDist = 99;
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (sec >= w.start && sec <= w.end) return 0.045;
    const d = sec < w.start ? w.start - sec : sec - w.end;
    if (d < minDist) minDist = d;
  }
  if (minDist <= 0.15) return 0.045;
  if (minDist >= 0.55) return 0.13;
  const t = (minDist - 0.15) / 0.4;
  return 0.045 + t * (0.13 - 0.045);
};

const buildCaptionChunks = (words: WordItem[]): WordItem[][] => {
  const chunks: WordItem[][] = [];
  let buf: WordItem[] = [];
  let chars = 0;
  for (const w of words) {
    const len = w.word.length;
    if (buf.length > 0 && (buf.length >= 4 || chars + len > 24)) {
      chunks.push(buf);
      buf = [];
      chars = 0;
    }
    buf.push(w);
    chars += len + 1;
  }
  if (buf.length > 0) chunks.push(buf);
  return chunks;
};

const getLayout = (s?: SceneItem): LayoutMode => {
  const l = s?.layout;
  if (l === "pip" || l === "split" || l === "full_graphic" || l === "full") return l;
  return "full";
};

export const ReelVideo: React.FC<ReelProps> = ({
  videoFile,
  bgmFile,
  sfxFile,
  brandHandle = "",
  videoDurationFrames,
  outro,
  sourceWidth = 1080,
  sourceHeight = 1920,
  faceAnchor = { x: 50, y: 42 },
  palette: customPalette,
  keywords = [],
  showCaptions = false,
  words,
  scenes,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentSec = frame / fps;
  const palette: DynamicPalette = { ...DEFAULT_PALETTE, ...(customPalette || {}) };

  const outroEnabled = Boolean(outro?.enabled && (outro?.headline || brandHandle));
  const outroFrames = outroEnabled ? Math.max(24, Math.round((outro?.durationSec ?? 1.6) * fps)) : 0;
  const mainVideoFrames = Math.max(
    30,
    videoDurationFrames || (outroEnabled ? Math.max(30, durationInFrames - outroFrames) : durationInFrames)
  );
  const outroFadeStart = Math.max(0, mainVideoFrames - 8);
  const inOutro = outroEnabled && frame >= outroFadeStart;
  const outroLocal = Math.max(0, frame - outroFadeStart);
  const outroAlpha = outroEnabled ? anim(outroLocal, 0, 8, "out") : 0;

  const normalizedScenes: SceneItem[] =
    scenes && scenes.length > 0
      ? scenes
      : [{ id: "s0", layout: "full", zoom: "in", start: 0, end: durationInFrames / fps }];

  let sceneIdx = normalizedScenes.findIndex((s) => currentSec >= s.start && currentSec < s.end);
  if (sceneIdx === -1) sceneIdx = normalizedScenes.length - 1;

  const currScene = normalizedScenes[sceneIdx];
  const prevScene = sceneIdx > 0 ? normalizedScenes[sceneIdx - 1] : null;
  const currLayout = getLayout(currScene);
  const prevLayout = prevScene ? getLayout(prevScene) : currLayout;

  const sceneStartFrame = Math.round(currScene.start * fps);
  const sceneEndFrame = Math.max(sceneStartFrame + 12, Math.round(currScene.end * fps));
  const sceneFrames = sceneEndFrame - sceneStartFrame;
  const localFrame = Math.max(0, frame - sceneStartFrame);

  const layoutChanged = prevLayout !== currLayout;
  const transFrames = Math.max(10, Math.min(22, Math.floor(sceneFrames * 0.2)));
  const morphT = layoutChanged ? anim(localFrame, 0, transFrames, "inOut") : 1;

  const splitBox = showCaptions
    ? LAYOUT_BOX.split
    : { ...LAYOUT_BOX.split, top: 985, height: 845, radius: 34 };
  const fromBox = prevLayout === "split" ? splitBox : LAYOUT_BOX[prevLayout];
  const toBox = currLayout === "split" ? splitBox : LAYOUT_BOX[currLayout];

  const fadeOnlyVideo = prevLayout === "full_graphic" || currLayout === "full_graphic";
  const staticBox = prevLayout === "full_graphic" ? toBox : fromBox;
  const vTop = fadeOnlyVideo ? staticBox.top : interpolate(morphT, [0, 1], [fromBox.top, toBox.top]);
  const vRight = fadeOnlyVideo ? staticBox.right : interpolate(morphT, [0, 1], [fromBox.right, toBox.right]);
  const vWidth = fadeOnlyVideo ? staticBox.width : interpolate(morphT, [0, 1], [fromBox.width, toBox.width]);
  const vHeight = fadeOnlyVideo ? staticBox.height : interpolate(morphT, [0, 1], [fromBox.height, toBox.height]);
  const vRadius = fadeOnlyVideo ? staticBox.radius : interpolate(morphT, [0, 1], [fromBox.radius, toBox.radius]);
  const vBorder = fadeOnlyVideo ? staticBox.border : interpolate(morphT, [0, 1], [fromBox.border, toBox.border]);
  const bgOpacity = interpolate(morphT, [0, 1], [fromBox.bgOpacity, toBox.bgOpacity]);
  const vOpacity = interpolate(morphT, [0, 1], [fromBox.videoOpacity, toBox.videoOpacity]);
  const targetFaceY = interpolate(morphT, [0, 1], [fromBox.targetFaceY, toBox.targetFaceY]);
  const baseExtraScale = interpolate(morphT, [0, 1], [fromBox.extraScale, toBox.extraScale]);

  let zoomScale = 1;
  if (currLayout === "full") {
    const zProg = anim(localFrame, 0, sceneFrames, "inOut");
    if (currScene.zoom === "in") zoomScale = interpolate(zProg, [0, 1], [1.0, 1.07]);
    else if (currScene.zoom === "out") zoomScale = interpolate(zProg, [0, 1], [1.07, 1.0]);
  }
  const finalVideoScale = baseExtraScale * zoomScale;

  // Dynamic per-scene face centering with smooth pan between scenes
  const prevAnchor = prevScene?.faceAnchor || faceAnchor;
  const currAnchor = currScene?.faceAnchor || faceAnchor;
  const panT = anim(localFrame, 0, Math.max(10, Math.min(18, Math.floor(sceneFrames * 0.2))), "inOut");
  const activeFaceX = prevScene ? interpolate(panT, [0, 1], [prevAnchor.x, currAnchor.x]) : currAnchor.x;
  const activeFaceY = prevScene ? interpolate(panT, [0, 1], [prevAnchor.y, currAnchor.y]) : currAnchor.y;

  const objPos = computeObjectPosition(
    vWidth, vHeight, sourceWidth, sourceHeight,
    activeFaceX ?? 50, activeFaceY ?? 42, targetFaceY
  );

  // Zero blank-gap stage envelope across consecutive visual scenes
  const isVisualScene = currLayout !== "full";
  const hasNext = sceneIdx < normalizedScenes.length - 1;
  const nextIsVisual = hasNext && getLayout(normalizedScenes[sceneIdx + 1]) !== "full";
  const stageInStart = layoutChanged && prevLayout === "full" ? Math.round(transFrames * 0.15) : 0;
  const stageIn = anim(localFrame, stageInStart, stageInStart + 6, "out");
  const fadeOutFrames = nextIsVisual ? 3 : 6;
  const stageOut = hasNext
    ? 1 - anim(localFrame, Math.max(stageInStart + 12, sceneFrames - fadeOutFrames), sceneFrames, "inOut")
    : 1;
  const stageOpacity = isVisualScene ? Math.max(0, Math.min(1, stageIn * stageOut)) : 0;

  const stageTop = currLayout === "split" ? 72 : currLayout === "full_graphic" ? 130 : 455;
  const stageBottom = currLayout === "split" ? 950 : currLayout === "full_graphic" ? 360 : 370;

  const driftX = Math.sin(frame / 42) * 26;
  const driftY = Math.cos(frame / 50) * 20;

  // Memoized Smart Captions
  const chunks = useMemo(() => (showCaptions ? buildCaptionChunks(words) : []), [showCaptions, words]);
  let currentChunk: WordItem[] = [];
  if (showCaptions && chunks.length > 0) {
    const exact = chunks.find((c) => currentSec >= c[0].start - 0.05 && currentSec <= c[c.length - 1].end + 0.18);
    if (exact) {
      currentChunk = exact;
    } else {
      const prev = [...chunks].reverse().find((c) => currentSec >= c[0].start);
      if (prev && currentSec - prev[prev.length - 1].end < 0.7) {
        currentChunk = prev;
      }
    }
  }
  const keywordSet = useMemo(() => new Set(keywords.map((k) => k.toLowerCase())), [keywords]);
  const captionOverBg = currLayout !== "full" && bgOpacity > 0.55;
  const captionBottom = currLayout === "split" ? 115 : 195;

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgFlat, fontFamily: ARABIC_FONT }}>
      <style>{`
        @font-face {
          font-family: 'Noto Sans Arabic';
          src: url('${staticFile("fonts/NotoSansArabic-Regular.ttf")}') format('truetype');
          font-weight: 400 700;
          font-style: normal;
        }
        @font-face {
          font-family: 'Noto Sans Arabic';
          src: url('${staticFile("fonts/NotoSansArabic-Bold.ttf")}') format('truetype');
          font-weight: 800 900;
          font-style: normal;
        }
      `}</style>

      {bgmFile ? (
        <Audio
          src={staticFile(bgmFile)}
          volume={(f) => computeBgmVolume(f / fps, words)}
          loop
        />
      ) : null}
      {sfxFile ? <Audio src={staticFile(sfxFile)} volume={0.75} /> : null}

      {/* Studio Background */}
      <AbsoluteFill style={{ opacity: bgOpacity, background: palette.bg }}>
        <div
          style={{
            position: "absolute", top: 160 + driftY, left: -130 + driftX,
            width: 480, height: 480, borderRadius: "50%",
            background: palette.accentSoft, filter: "blur(72px)",
            opacity: palette.isDark ? 0.65 : 0.75,
          }}
        />
        <div
          style={{
            position: "absolute", bottom: 240 - driftY, right: -120 - driftX,
            width: 420, height: 420, borderRadius: "50%",
            background: palette.accent2, filter: "blur(95px)",
            opacity: palette.isDark ? 0.2 : 0.14,
          }}
        />
        <AbsoluteFill
          style={{
            backgroundImage: palette.isDark
              ? "linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px)"
              : "radial-gradient(rgba(15,23,42,0.08) 1.5px, transparent 1.5px)",
            backgroundSize: palette.isDark ? "56px 56px" : "38px 38px",
          }}
        />
      </AbsoluteFill>

      {/* Subtle Brand Handle Watermark (when brand.json sets handle) */}
      {brandHandle ? (
        <div
          dir="ltr"
          style={{
            position: "absolute",
            top: 28,
            left: 52,
            zIndex: 35,
            fontFamily: LATIN_FONT,
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: "0.02em",
            color: palette.text,
            background: "rgba(7, 11, 20, 0.52)",
            border: `1px solid ${palette.cardBorder}`,
            padding: "6px 16px",
            borderRadius: 999,
            opacity: 0.78,
          }}
        >
          {brandHandle}
        </div>
      ) : null}

      {/* Main Presenter Video with Dynamic Per-Scene Face Framing */}
      <div
        style={{
          position: "absolute",
          top: vTop, right: vRight, width: vWidth, height: vHeight,
          borderRadius: vRadius, overflow: "hidden", opacity: vOpacity,
          border: vBorder > 0.5 ? `${vBorder}px solid ${palette.isDark ? "rgba(255,255,255,0.22)" : "#ffffff"}` : "none",
          boxShadow: bgOpacity > 0.05 ? `0 24px 60px rgba(0, 0, 0, ${palette.isDark ? 0.5 : 0.16 * bgOpacity})` : "none",
          zIndex: 20,
        }}
      >
        <Sequence from={0} durationInFrames={mainVideoFrames} layout="none">
          <OffthreadVideo
            src={staticFile(videoFile)}
            style={{
              width: "100%", height: "100%", objectFit: "cover",
              objectPosition: objPos,
              transform: `scale(${finalVideoScale})`,
              transformOrigin: `50% ${targetFaceY}%`,
            }}
          />
        </Sequence>
      </div>

      {/* Deterministic Studio Motion Graphics Stage */}
      {isVisualScene && stageOpacity > 0.01 && (
        <div
          style={{
            position: "absolute",
            top: stageTop, bottom: stageBottom, left: 56, right: 56,
            display: "flex", alignItems: "center", justifyContent: "center",
            opacity: stageOpacity, zIndex: 15,
          }}
        >
          <GeneratedScene
            scene={currScene}
            localFrame={Math.max(0, localFrame - stageInStart)}
            sceneFrames={sceneFrames}
            fps={fps}
            palette={palette}
          />
        </div>
      )}

      {/* Upgraded Word-by-Word Pill Captions (opt-in via --show-captions) */}
      {showCaptions && currentChunk.length > 0 && (
        <div
          dir="rtl"
          style={{
            position: "absolute",
            bottom: captionBottom, left: 56, right: 56,
            display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: "center",
            columnGap: 12, rowGap: 10, zIndex: 30,
          }}
        >
          {currentChunk.map((w, i) => {
            const isNow = currentSec >= w.start && currentSec <= w.end;
            const isKw = keywordSet.has(w.word.toLowerCase());
            const latin = isLatinToken(w.word);
            const baseColor = captionOverBg ? palette.text : "#ffffff";

            return (
              <span
                key={`${w.start}-${i}`}
                dir={latin ? "ltr" : "rtl"}
                style={{
                  unicodeBidi: "isolate",
                  fontFamily: latin ? LATIN_FONT : ARABIC_FONT,
                  fontSize: latin ? 42 : 46,
                  fontWeight: 900,
                  lineHeight: 1.35,
                  padding: isNow ? "4px 16px" : "4px 6px",
                  borderRadius: 16,
                  background: isNow ? palette.accent : captionOverBg ? "transparent" : "rgba(7, 11, 20, 0.55)",
                  color: isNow ? "#070b14" : isKw ? palette.accent : baseColor,
                  textShadow: isNow || captionOverBg ? "none" : "0 4px 14px rgba(0, 0, 0, 0.55)",
                  transform: isNow ? "scale(1.06)" : "scale(1)",
                }}
              >
                {w.word}
              </span>
            );
          })}
        </div>
      )}

      {/* Studio Outro CTA Card (configured via brand.json) */}
      {inOutro && outroAlpha > 0.01 && (
        <AbsoluteFill
          dir="rtl"
          style={{
            background: palette.bg,
            opacity: outroAlpha,
            zIndex: 45,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: "80px 72px",
            gap: 34,
            fontFamily: ARABIC_FONT,
            boxSizing: "border-box",
          }}
        >
          <div
            style={{
              width: 128,
              height: 128,
              borderRadius: 36,
              background: `${palette.accent}22`,
              border: `3px solid ${palette.accent}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              transform: `scale(${range(anim(outroLocal, 0, 12, "out"), 0.82, 1)})`,
              boxShadow: `0 0 60px ${palette.accent}44`,
            }}
          >
            <TechIcon name="cloud" color={palette.accent} size={66} />
          </div>

          {brandHandle ? (
            <div
              dir="ltr"
              style={{
                fontFamily: LATIN_FONT,
                fontSize: 42,
                fontWeight: 900,
                color: palette.accent,
                background: `${palette.accent}18`,
                border: `2px solid ${palette.accent}66`,
                padding: "12px 34px",
                borderRadius: 999,
              }}
            >
              {brandHandle}
            </div>
          ) : null}

          {outro?.headline && (
            <div
              style={{
                fontSize: 54,
                fontWeight: 900,
                color: palette.text,
                textAlign: "center",
                lineHeight: 1.3,
              }}
            >
              {outro.headline}
            </div>
          )}

          {outro?.subtext && (
            <div
              style={{
                fontSize: 34,
                fontWeight: 700,
                color: palette.muted,
                textAlign: "center",
                lineHeight: 1.4,
              }}
            >
              {outro.subtext}
            </div>
          )}

          {outro?.cta && (
            <div
              style={{
                marginTop: 12,
                fontSize: 36,
                fontWeight: 900,
                color: "#070b14",
                background: palette.accent,
                padding: "18px 46px",
                borderRadius: 999,
                boxShadow: `0 18px 42px ${palette.accent}55`,
                transform: `scale(${range(anim(outroLocal, 4, 16, "out"), 0.88, 1)})`,
              }}
            >
              {outro.cta}
            </div>
          )}
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
