import React from "react";
import { Composition } from "remotion";
import { ReelVideo, ReelProps } from "./ReelVideo";
import { DEFAULT_PALETTE } from "./motionKit";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ReelVideo"
      component={ReelVideo as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={300}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{
        videoFile: "input.mp4",
        bgmFile: "",
        sfxFile: "",
        fps: 30,
        sourceWidth: 1080,
        sourceHeight: 1920,
        faceAnchor: { x: 50, y: 42 },
        palette: DEFAULT_PALETTE,
        keywords: [],
        showCaptions: false,
        durationInFrames: 300,
        words: [],
        scenes: [],
      }}
      calculateMetadata={({ props }) => {
        const p = props as unknown as ReelProps;
        const resolvedFps = Math.max(24, Math.min(60, Number(p.fps) || 30));
        return {
          durationInFrames: Math.max(30, Number(p.durationInFrames) || 300),
          fps: resolvedFps,
          width: 1080,
          height: 1920,
        };
      }}
    />
  );
};
