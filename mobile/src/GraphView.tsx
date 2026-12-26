import React, { useMemo } from "react";
import { View } from "react-native";
import Svg, { Circle, Line, Text as SvgText } from "react-native-svg";
import { Palette } from "./theme";
import { TraceEdge, TraceNode } from "./types";

type Props = {
  nodes: TraceNode[];
  edges: TraceEdge[];
  colors: Palette;
  start?: string;
};

export function GraphView({ nodes, edges, colors, start }: Props) {
  const width = 340;
  const height = 280;
  const layout = useMemo(() => {
    const shown = nodes.slice(0, 18);
    const cx = width / 2;
    const cy = height / 2;
    const radius = 100;
    return shown.map((node, index) => {
      const angle = (Math.PI * 2 * index) / Math.max(shown.length, 1) - Math.PI / 2;
      const r = node.id === start ? 0 : radius;
      return {
        ...node,
        x: cx + r * Math.cos(angle),
        y: cy + r * Math.sin(angle),
      };
    });
  }, [nodes, start]);

  const byId = Object.fromEntries(layout.map((n) => [n.id, n]));

  return (
    <View accessibilityLabel="Interactive fund flow graph of observed transfers">
      <Svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`}>
        {edges.slice(0, 40).map((edge, index) => {
          const a = byId[edge.from];
          const b = byId[edge.to];
          if (!a || !b) return null;
          const inferred = edge.relationship === "inferred";
          return (
            <Line
              key={`${edge.id}-${index}`}
              x1={a.x}
              y1={a.y}
              x2={b.x}
              y2={b.y}
              stroke={inferred ? colors.inferred : colors.accent}
              strokeWidth={inferred ? 1 : 2}
              strokeDasharray={inferred ? "4 4" : undefined}
            />
          );
        })}
        {layout.map((node) => (
          <React.Fragment key={node.id}>
            <Circle
              cx={node.x}
              cy={node.y}
              r={node.id === start ? 16 : 11}
              fill={node.id === start ? colors.accent : colors.card}
              stroke={colors.border}
              strokeWidth={2}
            />
            {node.id === start ? (
              <SvgText
                x={node.x}
                y={node.y + 32}
                fill={colors.muted}
                fontSize="9"
                textAnchor="middle"
              >
                {node.id.slice(0, 8)}
              </SvgText>
            ) : null}
          </React.Fragment>
        ))}
      </Svg>
    </View>
  );
}
