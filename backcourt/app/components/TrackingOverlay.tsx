/**
 * Draws bounding boxes for tracked players and the ball on top of the live
 * camera preview. Pure presentational component — takes normalized (0-1)
 * bbox coordinates from useLiveTracking and scales them to the view's
 * actual pixel size.
 */
import React from "react";
import { View, StyleSheet, Text } from "react-native";
import Svg, { Rect, Circle, Text as SvgText } from "react-native-svg";
import { LiveTrackedObject } from "../hooks/useLiveTracking";

type Props = {
  objects: LiveTrackedObject[];
  width: number;
  height: number;
  playerNamesById?: Record<string, string>;
};

const PLAYER_COLOR = "#22C55E";
const BALL_COLOR = "#F97316";

export function TrackingOverlay({ objects, width, height, playerNamesById = {} }: Props) {
  return (
    <View style={[StyleSheet.absoluteFill, { width, height }]} pointerEvents="none">
      <Svg width={width} height={height}>
        {objects.map((obj) => {
          const [x1, y1, x2, y2] = obj.bbox;
          const px = x1 * width;
          const py = y1 * height;
          const pw = (x2 - x1) * width;
          const ph = (y2 - y1) * height;

          if (obj.kind === "ball") {
            const cx = px + pw / 2;
            const cy = py + ph / 2;
            const r = Math.max(pw, ph) / 2;
            return (
              <Circle
                key={`ball-${obj.tracker_id}`}
                cx={cx}
                cy={cy}
                r={r}
                stroke={BALL_COLOR}
                strokeWidth={2}
                fill="none"
              />
            );
          }

          const label =
            (obj.player_id && playerNamesById[obj.player_id]) || `#${obj.tracker_id}`;

          return (
            <React.Fragment key={`player-${obj.tracker_id}`}>
              <Rect
                x={px}
                y={py}
                width={pw}
                height={ph}
                stroke={PLAYER_COLOR}
                strokeWidth={2}
                fill="none"
                rx={4}
              />
              <SvgText
                x={px}
                y={Math.max(12, py - 6)}
                fill={PLAYER_COLOR}
                fontSize={14}
                fontWeight="bold"
              >
                {label}
              </SvgText>
            </React.Fragment>
          );
        })}
      </Svg>
    </View>
  );
}
