"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { clock, metricLabel, metricValue } from "@/lib/format";
import type { Onset } from "@/lib/derive";
import type { Change, Series } from "@/lib/types";

const ROW_MAIN = 132;
const ROW_SMALL = 48;
const GAP = 28;
const TOP = 34;
const AXIS = 24;
const LEFT = 8;
const RIGHT = 12;
const BASELINE_MINUTES = 12; // the opening window the investigator treats as "normal"

/**
 * Small multiples on one shared time axis. The first series gets the tall row; deploys and the
 * alert cut across every row so cause and effect line up by eye. Missing telemetry is drawn as
 * a hatched "no data" region, never as a flat line.
 */
export function TimelineChart({
  series,
  changes,
  alertTs,
  windowStart,
  threshold,
  onsets,
}: {
  series: Series[];
  changes: Change[];
  alertTs: string;
  windowStart: string;
  threshold: { metric: string; value: number } | null;
  onsets: Onset[];
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.floor(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const t0 = new Date(windowStart).getTime();
  const t1 = new Date(alertTs).getTime();
  const heights = series.map((_, i) => (i === 0 ? ROW_MAIN : ROW_SMALL));
  const tops = heights.map((_, i) => TOP + heights.slice(0, i).reduce((a, h) => a + h + GAP, 0));
  const height = TOP + heights.reduce((a, h) => a + h + GAP, 0) + AXIS - GAP;
  const x = useCallback(
    (ms: number) => LEFT + ((ms - t0) / (t1 - t0)) * Math.max(1, width - LEFT - RIGHT),
    [t0, t1, width],
  );

  const rows = useMemo(
    () =>
      series.map((s, i) => {
        const pts = s.points.map(([t, v]) => ({ ms: new Date(t).getTime(), v }));
        const max = Math.max(...pts.map((p) => p.v), s.metric === threshold?.metric ? threshold.value : 0) * 1.12 || 1;
        return { s, pts, max, top: tops[i], h: heights[i] };
      }),
    [series, tops, heights, threshold],
  );

  const ticks = useMemo(() => {
    const out: number[] = [];
    for (let ms = Math.ceil(t0 / 600000) * 600000; ms <= t1; ms += 600000) out.push(ms);
    return out;
  }, [t0, t1]);

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const ms = t0 + ((e.clientX - r.left - LEFT) / Math.max(1, width - LEFT - RIGHT)) * (t1 - t0);
    setHover(Math.min(t1, Math.max(t0, Math.round(ms / 60000) * 60000)));
  };

  const primary = series[0];
  const summary = primary
    ? `${metricLabel(primary.metric)} for ${primary.service}, ${clock(windowStart, false)} to ${clock(alertTs, false)} UTC. ` +
      `${changes.length} change${changes.length === 1 ? "" : "s"} marked. Alert at ${clock(alertTs, false)}.`
    : "No telemetry to chart.";

  return (
    <div ref={wrap} className="relative select-none">
      {width === 0 ? (
        <div style={{ height }} aria-hidden="true" />
      ) : (
        <svg
          width={width}
          height={height}
          role="img"
          aria-label={summary}
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
          className="touch-pan-y"
        >
          <defs>
            <pattern id="nodata" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="6" className="stroke-border" strokeWidth="2" />
            </pattern>
          </defs>

          {rows.map(({ s, pts, max, top, h }, i) => {
            const y = (v: number) => top + h - (v / max) * h;
            const last = pts[pts.length - 1];
            const hoverPt = hover !== null ? pts.find((p) => p.ms === hover) : undefined;
            const shown = hoverPt ?? last;
            const d = pts.map((p, k) => `${k ? "L" : "M"}${x(p.ms).toFixed(1)},${y(p.v).toFixed(1)}`).join("");
            const gapFrom = last && last.ms < t1 - 120000 ? x(last.ms) : null;
            const onset = onsets.find((o) => o.service === s.service && o.metric === s.metric);
            const onsetPt = onset ? pts.find((p) => p.ms === new Date(onset.ts).getTime()) : undefined;
            const showThreshold = threshold && s.metric === threshold.metric && s.service === primary.service;
            return (
              <g key={`${s.service}:${s.metric}`}>
                <text x={LEFT} y={top - 7} className="fill-foreground-strong text-[12px] font-medium">
                  {s.service} <tspan className="fill-muted-foreground font-normal">{metricLabel(s.metric)}</tspan>
                </text>
                {shown && (
                  <text x={width - RIGHT} y={top - 7} textAnchor="end" className="fill-foreground-strong font-mono text-[12px] tabular-nums">
                    {metricValue(s.metric, shown.v)}
                  </text>
                )}
                <line x1={LEFT} x2={width - RIGHT} y1={top + h} y2={top + h} className="stroke-border" />
                <line x1={LEFT} x2={width - RIGHT} y1={top} y2={top} className="stroke-border" strokeDasharray="2 4" />
                {i === 0 && (
                  <g>
                    <rect x={x(t0)} y={top} width={x(t0 + BASELINE_MINUTES * 60000) - x(t0)} height={h} className="fill-muted" />
                    <text x={x(t0) + 6} y={top + 14} className="fill-muted-foreground text-[11px]">
                      normal
                    </text>
                  </g>
                )}
                {gapFrom !== null && (
                  <g>
                    <rect x={gapFrom} y={top} width={x(t1) - gapFrom} height={h} fill="url(#nodata)" />
                    <text x={(gapFrom + x(t1)) / 2} y={top + h / 2 + 4} textAnchor="middle" className="fill-warning text-[12px] font-medium">
                      No data
                    </text>
                  </g>
                )}
                {showThreshold && threshold.value < max && (
                  <g>
                    <line x1={LEFT} x2={width - RIGHT} y1={y(threshold.value)} y2={y(threshold.value)} className="stroke-destructive" strokeDasharray="4 3" />
                    <text x={x(t0) + 6} y={y(threshold.value) - 4} className="fill-destructive text-[11px]">
                      alert threshold {metricValue(s.metric, threshold.value)}
                    </text>
                  </g>
                )}
                <path d={d} fill="none" className="stroke-foreground-strong" strokeWidth={i === 0 ? 1.75 : 1.25} strokeLinejoin="round" />
                {onsetPt && (
                  <g>
                    <circle cx={x(onsetPt.ms)} cy={y(onsetPt.v)} r="3.5" className="fill-card stroke-foreground-strong" strokeWidth="1.75" />
                    {i === 0 && (
                      <text x={x(onsetPt.ms) - 6} y={y(onsetPt.v) - 8} textAnchor="end" className="fill-foreground-strong text-[11px] font-medium">
                        onset {clock(onset!.ts, false)}
                      </text>
                    )}
                  </g>
                )}
              </g>
            );
          })}

          {changes
            .filter((c) => new Date(c.ts).getTime() >= t0 && new Date(c.ts).getTime() <= t1)
            .map((c, k) => {
              const cx = x(new Date(c.ts).getTime());
              return (
                <g key={c.id}>
                  <line x1={cx} x2={cx} y1={TOP - 4} y2={height - AXIS} className="stroke-primary" strokeDasharray="3 3" />
                  <circle cx={cx} cy={height - AXIS} r="3" className="fill-primary" />
                  <text
                    x={cx + (cx > width - 90 ? -5 : 5)}
                    y={height - AXIS - 6 - (k % 2) * 13}
                    textAnchor={cx > width - 90 ? "end" : "start"}
                    className="fill-primary font-mono text-[11px]"
                  >
                    {c.service} {c.version}
                  </text>
                </g>
              );
            })}

          <g>
            <line x1={x(t1) - 0.5} x2={x(t1) - 0.5} y1={TOP - 4} y2={height - AXIS} className="stroke-destructive" strokeWidth="1.5" />
            <text x={x(t1) - 6} y={11} textAnchor="end" className="fill-destructive text-[11px] font-medium">
              Alert {clock(alertTs, false)}
            </text>
          </g>

          {ticks.map((ms) => {
            const tx = x(ms);
            // Keep edge labels inside the drawing instead of letting them clip.
            const anchor = tx < LEFT + 14 ? "start" : tx > width - RIGHT - 14 ? "end" : "middle";
            return (
              <text key={ms} x={anchor === "start" ? LEFT : anchor === "end" ? width - RIGHT : tx} y={height - 6} textAnchor={anchor} className="fill-muted-foreground font-mono text-[11px] tabular-nums">
                {clock(new Date(ms).toISOString(), false)}
              </text>
            );
          })}

          {hover !== null && (
            <line x1={x(hover)} x2={x(hover)} y1={TOP - 4} y2={height - AXIS} className="stroke-muted-foreground" strokeWidth="1" />
          )}
        </svg>
      )}
      <details className="mt-2 text-xs text-muted-foreground">
        <summary className="cursor-pointer rounded-sm py-1 hover:text-foreground">View chart data as a table</summary>
        <div className="mt-2 max-h-56 overflow-auto rounded-md border">
          <table className="w-full text-left font-mono text-[11px] tabular-nums">
            <thead className="sticky top-0 bg-muted">
              <tr>
                <th scope="col" className="px-2 py-1 font-medium">UTC</th>
                {series.map((s) => (
                  <th key={`${s.service}:${s.metric}`} scope="col" className="px-2 py-1 font-medium">
                    {s.service} {metricLabel(s.metric)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(series[0]?.points ?? []).filter((_, i) => i % 5 === 0).map(([t]) => (
                <tr key={t} className="border-t">
                  <td className="px-2 py-1">{clock(t, false)}</td>
                  {series.map((s) => {
                    const p = s.points.find(([pt]) => pt === t);
                    return (
                      <td key={`${s.service}:${s.metric}`} className="px-2 py-1">
                        {p ? metricValue(s.metric, p[1]) : "no data"}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
