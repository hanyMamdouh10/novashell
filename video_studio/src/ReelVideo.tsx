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
import { SafeZone } from "./StudioScenes";

export interface WordItem {
  word: string;
  start: number;
  end: number;
}

export interface CameraShot {
  start: number;
  end: number;
  mode: "wide" | "punch_in" | "slow_in" | "slow_out";
}

export interface SceneItem {
  id?: string;
  layout?: "full" | "pip" | "split" | "full_graphic" | "side_card" | "callout" | "stamp" | "lower_third";
  zone?: SafeZone;
  camera?: "wide" | "punch_in" | "slow_in" | "slow_out";
  card_side?: "auto" | "left" | "right";
  card_enter?: "slide" | "scale" | "rise" | "fade";
  scene_accent?: string;
  zoom?: "in" | "out" | "none";
  start: number;
  end: number;
  title?: string;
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
  aspect?: "9:16" | "16:9";
  width?: number;
  height?: number;
  ambientStyle?: "grid" | "dots" | "orbs" | "mesh";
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
  cameraTrack?: CameraShot[];
  words: WordItem[];
  scenes: SceneItem[];
}

type LayoutMode = "full" | "pip" | "split" | "full_graphic" | "side_card" | "callout" | "stamp" | "lower_third";

const LIGHT_OVERLAYS = new Set<LayoutMode>(["callout", "stamp", "lower_third"]);
const isPureLatin = (token: string) => !/[\u0600-\u06FF]/.test(token) && /^[A-Za-z0-9\+\#\.\-_\/:%]+$/.test(token);
const isValidHex = (s?: string) => Boolean(s && /^#[0-9a-fA-F]{6}$/.test(s.trim()));

const getLayout = (s?: SceneItem): LayoutMode => {
  const l = s?.layout;
  if (
    l === "pip" || l === "split" || l === "full_graphic" || l === "side_card" ||
    l === "callout" || l === "stamp" || l === "lower_third" || l === "full"
  ) {
    return l;
  }
  return "full";
};

const computeObjectPosition = (
  boxW: number, boxH: number, srcW: number, srcH: number,
  faceX: number, faceY: number, targetFaceX: number, targetFaceY: number
): string => {
  const srcAspect = Math.max(0.2, srcW / Math.max(1, srcH));
  const boxAspect = Math.max(0.2, boxW / Math.max(1, boxH));
  let posX = 50;
  let posY = 50;
  if (boxAspect > srcAspect + 0.02) {
    const scaledH = boxW / srcAspect;
    const overflowY = Math.max(1, scaledH - boxH);
    posY = Math.max(0, Math.min(100, (((faceY / 100) * scaledH - (targetFaceY / 100) * boxH) / overflowY) * 100));
  } else if (srcAspect > boxAspect + 0.02) {
    const scaledW = boxH * srcAspect;
    const overflowX = Math.max(1, scaledW - boxW);
    posX = Math.max(0, Math.min(100, (((faceX / 100) * scaledW - (targetFaceX / 100) * boxW) / overflowX) * 100));
  }
  return `${posX.toFixed(1)}% ${posY.toFixed(1)}%`;
};

const computeEyeOrigin = (
  boxW: number, boxH: number, srcW: number, srcH: number,
  faceX: number, faceY: number, targetFaceX: number, targetFaceY: number
): string => {
  const srcAspect = Math.max(0.2, srcW / Math.max(1, srcH));
  const boxAspect = Math.max(0.2, boxW / Math.max(1, boxH));
  const ox = srcAspect > boxAspect + 0.02 ? targetFaceX : faceX;
  const oy = boxAspect > srcAspect + 0.02 ? targetFaceY : faceY;
  return `${ox.toFixed(1)}% ${oy.toFixed(1)}%`;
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
  return 0.045 + ((minDist - 0.15) / 0.4) * (0.13 - 0.045);
};

const buildCaptionChunks = (words: WordItem[]): WordItem[][] => {
  const chunks: WordItem[][] = [];
  let buf: WordItem[] = [];
  let chars = 0;
  for (const w of words) {
    if (buf.length > 0 && (buf.length >= 4 || chars + w.word.length > 24)) {
      chunks.push(buf);
      buf = [];
      chars = 0;
    }
    buf.push(w);
    chars += w.word.length + 1;
  }
  if (buf.length > 0) chunks.push(buf);
  return chunks;
};

interface BoxSpec {
  top: number; right: number; width: number; height: number;
  radius: number; border: number; bgOpacity: number; videoOpacity: number;
  targetFaceX: number; targetFaceY: number; extraScale: number;
}

const getBoxSpec = (layout: LayoutMode, width: number, height: number, showCaptions: boolean): BoxSpec => {
  const isWide = width > height;
  if (isWide) {
    switch (layout) {
      case "pip":
        return { top: 52, right: 56, width: 250, height: 250, radius: 125, border: 6, bgOpacity: 1, videoOpacity: 1, targetFaceX: 50, targetFaceY: 42, extraScale: 1.12 };
      case "split":
        return { top: 90, right: 56, width: Math.round(width * 0.42), height: height - 180, radius: 30, border: 5, bgOpacity: 1, videoOpacity: 1, targetFaceX: 50, targetFaceY: 40, extraScale: 1.0 };
      case "full_graphic":
        return { top: 80, right: 80, width: 200, height: 200, radius: 100, border: 4, bgOpacity: 1, videoOpacity: 0, targetFaceX: 50, targetFaceY: 42, extraScale: 1.15 };
      case "side_card":
        return { top: 0, right: 0, width, height, radius: 0, border: 0, bgOpacity: 0.25, videoOpacity: 1, targetFaceX: 50, targetFaceY: 40, extraScale: 1.05 };
      case "callout":
      case "stamp":
      case "lower_third":
      case "full":
      default:
        return { top: 0, right: 0, width, height, radius: 0, border: 0, bgOpacity: 0, videoOpacity: 1, targetFaceX: 50, targetFaceY: 40, extraScale: 1.0 };
    }
  }
  switch (layout) {
    case "pip":
      return { top: 86, right: 64, width: 340, height: 340, radius: 170, border: 8, bgOpacity: 1, videoOpacity: 1, targetFaceX: 50, targetFaceY: 44, extraScale: 1.12 };
    case "split":
      return { top: showCaptions ? 1005 : 985, right: 54, width: width - 108, height: showCaptions ? 625 : 845, radius: 34, border: 6, bgOpacity: 1, videoOpacity: 1, targetFaceX: 50, targetFaceY: 40, extraScale: 1.0 };
    case "side_card":
      return { top: 970, right: 48, width: width - 96, height: 870, radius: 36, border: 5, bgOpacity: 1, videoOpacity: 1, targetFaceX: 50, targetFaceY: 40, extraScale: 1.02 };
    case "full_graphic":
      return { top: 120, right: 120, width: 240, height: 240, radius: 120, border: 6, bgOpacity: 1, videoOpacity: 0, targetFaceX: 50, targetFaceY: 42, extraScale: 1.2 };
    case "callout":
    case "stamp":
    case "lower_third":
    case "full":
    default:
      return { top: 0, right: 0, width, height, radius: 0, border: 0, bgOpacity: 0, videoOpacity: 1, targetFaceX: 50, targetFaceY: 42, extraScale: 1.0 };
  }
};

/** Maps spatial_analyzer safe_callout_zones to exact pixel anchors */
const getZoneStyle = (
  zone: SafeZone | undefined,
  cardSide: "left" | "right",
  layout: LayoutMode,
  isWide: boolean,
  width: number
): React.CSSProperties => {
  const z: SafeZone =
    zone ||
    (layout === "lower_third"
      ? cardSide === "right" ? "bottom_right" : "bottom_left"
      : isWide
        ? cardSide === "right" ? "top_right" : "top_left"
        : "top_right");

  const maxW = isWide ? Math.round(width * (layout === "stamp" ? 0.42 : 0.38)) : width - 96;
  const base: React.CSSProperties = { position: "absolute", zIndex: 28, maxWidth: maxW, display: "flex" };

  if (!isWide) {
    if (z === "bottom_left" || z === "bottom_right" || z === "center_lower") {
      return { ...base, bottom: 350, left: 48, right: 48, justifyContent: "center" };
    }
    return { ...base, top: 136, left: 48, right: 48, justifyContent: "center" };
  }

  switch (z) {
    case "top_right":
      return { ...base, top: 78, right: 64, justifyContent: "flex-end" };
    case "top_left":
      return { ...base, top: 78, left: 64, justifyContent: "flex-start" };
    case "bottom_right":
      return { ...base, bottom: 118, right: 68, justifyContent: "flex-end" };
    case "bottom_left":
      return { ...base, bottom: 118, left: 68, justifyContent: "flex-start" };
    case "right_mid":
      return { ...base, top: "46%", right: 64, transform: "translateY(-50%)", justifyContent: "flex-end" };
    case "left_mid":
      return { ...base, top: "46%", left: 64, transform: "translateY(-50%)", justifyContent: "flex-start" };
    case "center_lower":
    default:
      return { ...base, bottom: 112, left: 120, right: 120, maxWidth: width - 240, justifyContent: "center" };
  }
};

export const ReelVideo: React.FC<ReelProps> = ({
  videoFile, bgmFile, sfxFile, ambientStyle = "grid", brandHandle = "",
  videoDurationFrames, outro, sourceWidth = 1080, sourceHeight = 1920,
  faceAnchor = { x: 50, y: 42 }, palette: customPalette, keywords = [],
  showCaptions = false, cameraTrack = [], words, scenes,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();
  const isWide = width > height;
  const currentSec = frame / fps;
  const basePalette: DynamicPalette = { ...DEFAULT_PALETTE, ...(customPalette || {}) };

  const outroEnabled = Boolean(outro?.enabled && (outro?.headline || brandHandle));
  const outroFrames = outroEnabled ? Math.max(24, Math.round((outro?.durationSec ?? 1.6) * fps)) : 0;
  const mainVideoFrames = Math.max(30, videoDurationFrames || (outroEnabled ? Math.max(30, durationInFrames - outroFrames) : durationInFrames));
  const outroFadeStart = Math.max(0, mainVideoFrames - 8);
  const inOutro = outroEnabled && frame >= outroFadeStart;
  const outroLocal = Math.max(0, frame - outroFadeStart);
  const outroAlpha = outroEnabled ? anim(outroLocal, 0, 8, "out") : 0;

  const normalizedScenes: SceneItem[] =
    scenes && scenes.length > 0 ? scenes : [{ id: "s0", layout: "full", zoom: "in", start: 0, end: durationInFrames / fps }];

  let sceneIdx = normalizedScenes.findIndex((s) => currentSec >= s.start && currentSec < s.end);
  if (sceneIdx === -1) sceneIdx = normalizedScenes.length - 1;

  const currScene = normalizedScenes[sceneIdx];
  const prevScene = sceneIdx > 0 ? normalizedScenes[sceneIdx - 1] : null;
  const currLayout = getLayout(currScene);
  const prevLayout = prevScene ? getLayout(prevScene) : currLayout;

  const activePalette: DynamicPalette = isValidHex(currScene?.scene_accent)
    ? { ...basePalette, accent: currScene.scene_accent!.trim(), accentSoft: `${currScene.scene_accent!.trim()}29` }
    : basePalette;

  const sceneStartFrame = Math.round(currScene.start * fps);
  const sceneEndFrame = Math.max(sceneStartFrame + 12, Math.round(currScene.end * fps));
  const sceneFrames = sceneEndFrame - sceneStartFrame;
  const localFrame = Math.max(0, frame - sceneStartFrame);

  const layoutChanged = prevLayout !== currLayout;
  const transFrames = Math.max(10, Math.min(20, Math.floor(sceneFrames * 0.18)));
  const morphT = layoutChanged ? anim(localFrame, 0, transFrames, "inOut") : 1;

  const fromBox = getBoxSpec(prevLayout, width, height, showCaptions);
  const toBox = getBoxSpec(currLayout, width, height, showCaptions);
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
  const targetFaceX = interpolate(morphT, [0, 1], [fromBox.targetFaceX, toBox.targetFaceX]);
  const targetFaceY = interpolate(morphT, [0, 1], [fromBox.targetFaceY, toBox.targetFaceY]);
  const baseExtraScale = interpolate(morphT, [0, 1], [fromBox.extraScale, toBox.extraScale]);

  // TRACK 1: Real Human-Editor A-Roll Camera Choreography (instant punch-in jump-cuts!)
  let camScale = 1.0;
  const isFullBleedCamera = currLayout === "full" || LIGHT_OVERLAYS.has(currLayout);
  if (isFullBleedCamera) {
    const activeShot = cameraTrack.find((c) => currentSec >= c.start && currentSec < c.end);
    const camMode = activeShot?.mode || currScene.camera || (currScene.zoom === "in" ? "slow_in" : currScene.zoom === "out" ? "slow_out" : "wide");
    const shotStartF = activeShot ? Math.round(activeShot.start * fps) : sceneStartFrame;
    const shotFrames = activeShot ? Math.max(8, Math.round((activeShot.end - activeShot.start) * fps)) : Math.max(8, sceneFrames);
    const shotLocalF = Math.max(0, frame - shotStartF);
    const drift = interpolate(shotLocalF, [0, shotFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

    if (camMode === "punch_in") {
      // Crisp 1-frame jump-cut punch-in to 1.14x with subtle living breath
      camScale = 1.14 + drift * 0.015;
    } else if (camMode === "slow_in") {
      camScale = 1.0 + drift * 0.045;
    } else if (camMode === "slow_out") {
      camScale = 1.045 - drift * 0.045;
    } else {
      camScale = 1.0;
    }
  }
  const finalVideoScale = baseExtraScale * camScale;

  const prevAnchor = prevScene?.faceAnchor || faceAnchor;
  const currAnchor = currScene?.faceAnchor || faceAnchor;
  const panT = anim(localFrame, 0, Math.max(10, Math.min(18, Math.floor(sceneFrames * 0.2))), "inOut");
  const activeFaceX = prevScene ? interpolate(panT, [0, 1], [prevAnchor.x, currAnchor.x]) : currAnchor.x;
  const activeFaceY = prevScene ? interpolate(panT, [0, 1], [prevAnchor.y, currAnchor.y]) : currAnchor.y;

  const rawSide = currScene?.card_side || "auto";
  const cardSide: "left" | "right" =
    rawSide === "left" || rawSide === "right" ? rawSide : activeFaceX < 44 ? "right" : "left";

  const sideCardActive = isWide && currLayout === "side_card";
  const wasSideCard = isWide && prevLayout === "side_card";
  const sideShiftProgress = sideCardActive ? (wasSideCard ? 1 : morphT) : wasSideCard ? 1 - morphT : 0;

  const idealSpeakerShift =
    cardSide === "left"
      ? Math.max(6, Math.min(19, (71 - activeFaceX) * 0.7))
      : -Math.max(6, Math.min(19, (activeFaceX - 29) * 0.7));
  const videoShiftXPct = sideShiftProgress * idealSpeakerShift;

  const objPos = computeObjectPosition(vWidth, vHeight, sourceWidth, sourceHeight, activeFaceX ?? 50, activeFaceY ?? 42, targetFaceX, targetFaceY);
  const eyeOrigin = computeEyeOrigin(vWidth, vHeight, sourceWidth, sourceHeight, activeFaceX ?? 50, activeFaceY ?? 42, targetFaceX, targetFaceY);

  const videoMask =
    sideShiftProgress > 0.05
      ? cardSide === "left"
        ? "linear-gradient(to right, transparent 0%, rgba(0,0,0,0.22) 26%, black 54%, black 100%)"
        : "linear-gradient(to left, transparent 0%, rgba(0,0,0,0.22) 26%, black 54%, black 100%)"
      : undefined;

  // Stationary watermark side (only rendered if brandHandle is explicitly non-empty)
  const hasLeftStage = isWide && normalizedScenes.some((s) => {
    const l = getLayout(s);
    if (l !== "side_card" && !LIGHT_OVERLAYS.has(l)) return false;
    if (s.zone && s.zone.includes("left")) return true;
    const rs = s.card_side || "auto";
    return rs === "left" || (rs === "auto" && (s.faceAnchor?.x ?? faceAnchor.x) >= 44);
  });

  const isVisualScene = currLayout !== "full";
  const isLightOverlay = LIGHT_OVERLAYS.has(currLayout);
  const hasNext = sceneIdx < normalizedScenes.length - 1;
  const nextIsHeavyVisual = hasNext && !["full", "callout", "stamp", "lower_third"].includes(getLayout(normalizedScenes[sceneIdx + 1]));
  const stageInStart = layoutChanged && (prevLayout === "full" || LIGHT_OVERLAYS.has(prevLayout)) && !isLightOverlay ? Math.round(transFrames * 0.14) : 0;
  const stageIn = anim(localFrame, stageInStart, stageInStart + 8, "out");
  const fadeOutFrames = nextIsHeavyVisual ? 3 : 6;
  const outStart = Math.max(stageInStart + 10, sceneFrames - fadeOutFrames);
  const stageOut = hasNext ? 1 - anim(localFrame, outStart, Math.max(outStart + 2, sceneFrames), "inOut") : 1;
  const stageOpacity = isVisualScene ? Math.max(0, Math.min(1, stageIn * stageOut)) : 0;

  const enterMode = currScene?.card_enter || "slide";
  const enterDX = enterMode === "slide" ? range(stageIn, cardSide === "left" ? -34 : 34, 0) : 0;
  const enterDY = enterMode === "rise" ? range(stageIn, 28, 0) : enterMode === "fade" ? range(stageIn, 8, 0) : 0;
  const enterScale = enterMode === "scale" ? range(stageIn, 0.91, 1) : 1;

  let stageStyle: React.CSSProperties;
  if (isLightOverlay) {
    stageStyle = {
      ...getZoneStyle(currScene.zone, cardSide, currLayout, isWide, width),
      opacity: stageOpacity,
    };
  } else if (isWide) {
    if (currLayout === "side_card") {
      stageStyle = {
        position: "absolute",
        top: "50%",
        left: cardSide === "left" ? 60 : undefined,
        right: cardSide === "right" ? 60 : undefined,
        width: Math.round(width * 0.47),
        maxHeight: height - 110,
        background: "linear-gradient(155deg, rgba(11, 18, 34, 0.86) 0%, rgba(7, 11, 22, 0.92) 100%)",
        backdropFilter: "blur(22px)",
        WebkitBackdropFilter: "blur(22px)",
        border: `1.5px solid ${activePalette.accent}52`,
        borderRadius: 32,
        padding: "28px 34px",
        boxShadow: `0 28px 76px rgba(0, 0, 0, 0.54), 0 0 40px ${activePalette.accent}1f`,
        display: "flex", alignItems: "center", justifyContent: "center",
        opacity: stageOpacity,
        transform: `translate(${enterDX}px, calc(-50% + ${enterDY}px)) scale(${enterScale})`,
        zIndex: 25, boxSizing: "border-box",
      };
    } else if (currLayout === "split") {
      stageStyle = { position: "absolute", top: 76, bottom: 76, left: 60, right: Math.round(width * 0.42) + 92, display: "flex", alignItems: "center", justifyContent: "center", opacity: stageOpacity, zIndex: 15 };
    } else if (currLayout === "pip") {
      stageStyle = { position: "absolute", top: 72, bottom: 72, left: 96, right: 340, display: "flex", alignItems: "center", justifyContent: "center", opacity: stageOpacity, zIndex: 15 };
    } else {
      stageStyle = { position: "absolute", top: 64, bottom: 64, left: 160, right: 160, display: "flex", alignItems: "center", justifyContent: "center", opacity: stageOpacity, zIndex: 15 };
    }
  } else {
    const sTop = currLayout === "split" || currLayout === "side_card" ? 72 : currLayout === "full_graphic" ? 130 : 455;
    const sBot = currLayout === "split" || currLayout === "side_card" ? 965 : currLayout === "full_graphic" ? 360 : 370;
    if (currLayout === "side_card") {
      stageStyle = {
        position: "absolute",
        top: 510,
        left: 48,
        right: 48,
        maxHeight: 860,
        transform: `translateY(calc(-50% + ${enterDY}px)) scale(${enterScale})`,
        background: "linear-gradient(155deg, rgba(11, 18, 34, 0.88) 0%, rgba(7, 11, 22, 0.94) 100%)",
        border: `1.5px solid ${activePalette.accent}52`,
        borderRadius: 32,
        padding: "26px 24px",
        boxShadow: `0 22px 58px rgba(0, 0, 0, 0.52), 0 0 32px ${activePalette.accent}20`,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        opacity: stageOpacity,
        zIndex: 15,
        boxSizing: "border-box",
      };
    } else {
      stageStyle = { position: "absolute", top: sTop, bottom: sBot, left: 48, right: 48, display: "flex", alignItems: "center", justifyContent: "center", opacity: stageOpacity, zIndex: 15, boxSizing: "border-box" };
    }
  }

  const driftX = Math.sin(frame / 42) * 28;
  const driftY = Math.cos(frame / 50) * 22;

  const chunks = useMemo(() => (showCaptions ? buildCaptionChunks(words) : []), [showCaptions, words]);
  let currentChunk: WordItem[] = [];
  if (showCaptions && chunks.length > 0) {
    const exact = chunks.find((c) => currentSec >= c[0].start - 0.05 && currentSec <= c[c.length - 1].end + 0.18);
    if (exact) currentChunk = exact;
    else {
      const prev = [...chunks].reverse().find((c) => currentSec >= c[0].start);
      if (prev && currentSec - prev[prev.length - 1].end < 0.7) currentChunk = prev;
    }
  }
  const keywordSet = useMemo(() => new Set(keywords.map((k) => k.toLowerCase())), [keywords]);
  const captionOverBg = currLayout !== "full" && !isLightOverlay && bgOpacity > 0.55;
  const captionBottom = isWide ? 48 : currLayout === "split" ? 115 : 195;

  return (
    <AbsoluteFill style={{ backgroundColor: activePalette.bgFlat, fontFamily: ARABIC_FONT }}>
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

      {bgmFile ? <Audio src={staticFile(bgmFile)} volume={(f) => computeBgmVolume(f / fps, words)} loop /> : null}
      {sfxFile ? <Audio src={staticFile(sfxFile)} volume={0.72} /> : null}

      {/* Ambient Studio Background */}
      <AbsoluteFill style={{ opacity: sideShiftProgress > 0.01 ? Math.max(bgOpacity, sideShiftProgress) : bgOpacity, background: activePalette.bg }}>
        <div style={{ position: "absolute", top: 140 + driftY, left: -120 + driftX, width: isWide ? 620 : 480, height: isWide ? 620 : 480, borderRadius: "50%", background: activePalette.accentSoft, filter: "blur(84px)", opacity: activePalette.isDark ? 0.65 : 0.75 }} />
        <div style={{ position: "absolute", bottom: 160 - driftY, right: -100 - driftX, width: isWide ? 540 : 420, height: isWide ? 540 : 420, borderRadius: "50%", background: activePalette.accent2, filter: "blur(100px)", opacity: activePalette.isDark ? 0.22 : 0.14 }} />
        {ambientStyle === "mesh" ? (
          <AbsoluteFill style={{ background: `radial-gradient(circle at ${22 + driftX * 0.15}% ${30 + driftY * 0.15}%, ${activePalette.accent}22, transparent 48%), radial-gradient(circle at ${78 - driftX * 0.15}% ${72 - driftY * 0.15}%, ${activePalette.accent2}1e, transparent 46%)` }} />
        ) : ambientStyle === "orbs" ? null : (
          <AbsoluteFill style={{ backgroundImage: ambientStyle === "dots" ? "radial-gradient(rgba(148,163,184,0.16) 1.5px, transparent 1.5px)" : "linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px)", backgroundSize: ambientStyle === "dots" ? "36px 36px" : "56px 56px" }} />
        )}
      </AbsoluteFill>

      {/* Optional Brand Handle (completely hidden when empty) */}
      {brandHandle && outroAlpha < 0.98 ? (
        <div dir="ltr" style={{ position: "absolute", top: isWide ? 24 : 28, left: hasLeftStage ? undefined : 46, right: hasLeftStage ? 46 : undefined, zIndex: 35, fontFamily: LATIN_FONT, fontSize: isWide ? 20 : 22, fontWeight: 800, letterSpacing: "0.02em", color: activePalette.text, background: "rgba(7, 11, 20, 0.56)", border: `1px solid ${activePalette.cardBorder}`, padding: "6px 16px", borderRadius: 999, opacity: 0.82 * (1 - outroAlpha) }}>
          {brandHandle}
        </div>
      ) : null}

      {/* Main Presenter Video with Eye-Locked Punch-In & Smooth Pre-Outro Audio Fade */}
      <div style={{ position: "absolute", top: vTop, right: vRight, width: vWidth, height: vHeight, borderRadius: vRadius, overflow: "hidden", opacity: vOpacity, border: vBorder > 0.5 ? `${vBorder}px solid ${activePalette.isDark ? "rgba(255,255,255,0.22)" : "#ffffff"}` : "none", boxShadow: !sideCardActive && bgOpacity > 0.05 ? "0 24px 60px rgba(0, 0, 0, 0.45)" : "none", WebkitMaskImage: videoMask, maskImage: videoMask, zIndex: 20 }}>
        <Sequence from={0} durationInFrames={mainVideoFrames} layout="none">
          <OffthreadVideo
            src={staticFile(videoFile)}
            volume={(f) =>
              outroEnabled
                ? interpolate(
                    f,
                    [Math.max(0, mainVideoFrames - 12), Math.max(1, mainVideoFrames - 1)],
                    [1, 0],
                    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                  )
                : 1
            }
            style={{
              width: "100%", height: "100%", objectFit: "cover",
              objectPosition: objPos,
              transform: `translateX(${videoShiftXPct}%) scale(${finalVideoScale})`,
              transformOrigin: eyeOrigin,
            }}
          />
        </Sequence>
      </div>

      {/* TRACK 2: Motion Graphics / Kinetic Stamp / Lower-Third / Glass Side Card */}
      {isVisualScene && stageOpacity > 0.01 && (
        <div style={stageStyle}>
          <GeneratedScene
            scene={currScene}
            localFrame={Math.max(0, localFrame - stageInStart)}
            sceneFrames={sceneFrames}
            fps={fps}
            palette={activePalette}
            isWide={isWide}
            inSideCard={currLayout === "side_card"}
          />
        </div>
      )}

      {/* Word-by-Word Pill Captions (opt-in) */}
      {showCaptions && currentChunk.length > 0 && (
        <div dir="rtl" style={{ position: "absolute", bottom: captionBottom, left: isWide && sideCardActive && cardSide === "left" ? Math.round(width * 0.50) : 56, right: isWide && sideCardActive && cardSide === "right" ? Math.round(width * 0.50) : 56, display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: "center", columnGap: 12, rowGap: 10, zIndex: 32 }}>
          {currentChunk.map((w, i) => {
            const isNow = currentSec >= w.start && currentSec <= w.end;
            const isKw = keywordSet.has(w.word.toLowerCase());
            const latin = isPureLatin(w.word);
            const baseColor = captionOverBg ? activePalette.text : "#ffffff";
            return (
              <span key={`${w.start}-${i}`} dir={latin ? "ltr" : "rtl"} style={{ unicodeBidi: "isolate", fontFamily: latin ? LATIN_FONT : ARABIC_FONT, fontSize: isWide ? 36 : latin ? 42 : 46, fontWeight: 900, lineHeight: 1.35, padding: isNow ? "4px 14px" : "4px 6px", borderRadius: 14, background: isNow ? activePalette.accent : captionOverBg ? "transparent" : "rgba(7, 11, 20, 0.58)", color: isNow ? "#070b14" : isKw ? activePalette.accent : baseColor, textShadow: isNow || captionOverBg ? "none" : "0 4px 14px rgba(0, 0, 0, 0.55)", transform: isNow ? "scale(1.06)" : "scale(1)" }}>
                {w.word}
              </span>
            );
          })}
        </div>
      )}

      {/* Dual-Aspect Outro CTA */}
      {inOutro && outroAlpha > 0.01 && (
        <AbsoluteFill dir="rtl" style={{ background: activePalette.bg, opacity: outroAlpha, zIndex: 45, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: isWide ? "60px 120px" : "80px 72px", gap: isWide ? 24 : 34, fontFamily: ARABIC_FONT, boxSizing: "border-box" }}>
          <div style={{ width: isWide ? 104 : 128, height: isWide ? 104 : 128, borderRadius: isWide ? 28 : 36, background: `${activePalette.accent}22`, border: `3px solid ${activePalette.accent}`, display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${range(anim(outroLocal, 0, 12, "out"), 0.82, 1)})`, boxShadow: `0 0 60px ${activePalette.accent}44` }}>
            <TechIcon name="cloud" color={activePalette.accent} size={isWide ? 54 : 66} />
          </div>
          {brandHandle ? <div dir="ltr" style={{ fontFamily: LATIN_FONT, fontSize: isWide ? 34 : 42, fontWeight: 900, color: activePalette.accent, background: `${activePalette.accent}18`, border: `2px solid ${activePalette.accent}66`, padding: "10px 30px", borderRadius: 999 }}>{brandHandle}</div> : null}
          {outro?.headline && <div style={{ fontSize: isWide ? 48 : 54, fontWeight: 900, color: activePalette.text, textAlign: "center", lineHeight: 1.3 }}>{outro.headline}</div>}
          {outro?.subtext && <div style={{ fontSize: isWide ? 28 : 34, fontWeight: 700, color: activePalette.muted, textAlign: "center", lineHeight: 1.4 }}>{outro.subtext}</div>}
          {outro?.cta && <div style={{ marginTop: 8, fontSize: isWide ? 30 : 36, fontWeight: 900, color: "#070b14", background: activePalette.accent, padding: "16px 42px", borderRadius: 999, boxShadow: `0 18px 42px ${activePalette.accent}55`, transform: `scale(${range(anim(outroLocal, 4, 16, "out"), 0.88, 1)})` }}>{outro.cta}</div>}
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
