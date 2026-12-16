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
        sourceWidth: 1080,
        sourceHeight: 1920,
        faceAnchor: { x: 50, y: 46 },
        palette: DEFAULT_PALETTE,
        keywords: [],
        showCaptions: false,
        durationInFrames: 300,
        words: [],
        scenes: [],
      }}
      calculateMetadata={({ props }) => {
        const p = props as unknown as ReelProps;
        return {
          durationInFrames: Math.max(30, Number(p.durationInFrames) || 300),
          fps: 30,
          width: 1080,
          height: 1920,
        };
      }}
    />
  );
};
