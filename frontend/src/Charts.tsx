import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { MetricPoint } from "./api";

const series = [
  { key: "cpu_percent", label: "CPU", color: "#63e5f4" },
  { key: "memory_percent", label: "Memory", color: "#9a83ff" },
  { key: "disk_percent", label: "Disk", color: "#f5bd70" }
] as const;

export function ResourceChart({ data, title = "Resource utilization" }: {data: MetricPoint[]; title?: string}) {
  const rows = data.map(point => ({
    ...point,
    time: new Date(point.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
  }));
  return <section className="panel chart-panel">
    <div className="panel-heading"><div><span className="eyebrow">LIVE TELEMETRY</span><h2>{title}</h2></div><span className="live-dot">Streaming</span></div>
    <div className="chart-wrap">
      {rows.length ? <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 10, bottom: 0, left: -18 }}>
          <CartesianGrid stroke="#1b2a3d" strokeDasharray="3 6" vertical={false} />
          <XAxis dataKey="time" tick={{ fill: "#7789a1", fontSize: 10 }} axisLine={false} tickLine={false} minTickGap={28} />
          <YAxis domain={[0, 100]} tick={{ fill: "#7789a1", fontSize: 10 }} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={{ background: "#101c2c", border: "1px solid #27394f", borderRadius: 12, color: "#e8f0fb" }} />
          {series.map(s => <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />)}
        </LineChart>
      </ResponsiveContainer> : <div className="empty-state">Waiting for the first metric samples…</div>}
    </div>
    <div className="legend">{series.map(s => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div>
  </section>;
}

export function NetworkChart({ data }: {data: MetricPoint[]}) {
  const rows = data.map(x => ({ time: new Date(x.timestamp).toLocaleTimeString([], { minute: "2-digit", second: "2-digit" }), network_mbps: x.network_mbps }));
  return <section className="panel network-panel"><div className="panel-heading"><div><span className="eyebrow">THROUGHPUT</span><h2>Network activity</h2></div><span className="unit">Mbps</span></div>
    <div className="network-chart">{rows.length ? <ResponsiveContainer width="100%" height="100%">
      <LineChart data={rows}><CartesianGrid stroke="#1b2a3d" strokeDasharray="3 6" vertical={false} /><XAxis dataKey="time" hide /><YAxis tick={{ fill: "#7789a1", fontSize: 10 }} axisLine={false} tickLine={false} width={38} /><Tooltip contentStyle={{ background: "#101c2c", border: "1px solid #27394f", borderRadius: 12 }} /><Line dataKey="network_mbps" name="Network" stroke="#49b8ff" strokeWidth={2.2} dot={false} isAnimationActive={false} /></LineChart>
    </ResponsiveContainer> : <div className="empty-state">Waiting for samples…</div>}</div>
  </section>;
}


export function ForecastChart({forecast, label}: {forecast: any; label: string}) {
  const history = (forecast?.history || []).map((point: any) => ({
    time: new Date(point.timestamp).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"}),
    observed: point.value
  }));
  const future = (forecast?.values || []).map((value: number, index: number) => ({
    time: `+${index + 1}`,
    predicted: value,
    lower: forecast.lower?.[index],
    upper: forecast.upper?.[index]
  }));
  const data = [...history, ...future];
  return <div className="forecast-graph">
    <div className="forecast-graph-title">{label}<span>{forecast?.method || "unavailable"}</span></div>
    {data.length > 0 ? <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{top: 5, right: 5, bottom: 0, left: -22}}>
        <CartesianGrid stroke="#1b2a3d" strokeDasharray="3 6" vertical={false} />
        <XAxis dataKey="time" tick={{fill:"#6f8298",fontSize:8}} axisLine={false} tickLine={false} minTickGap={16} />
        <YAxis tick={{fill:"#6f8298",fontSize:8}} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={{background:"#101c2c",border:"1px solid #27394f",borderRadius:10,fontSize:10}} />
        <Line dataKey="observed" name="Historical" stroke="#62cce3" strokeWidth={1.8} dot={false} connectNulls={false} isAnimationActive={false} />
        <Line dataKey="predicted" name="Predicted" stroke="#bd9cff" strokeWidth={2} strokeDasharray="5 4" dot={false} connectNulls={false} isAnimationActive={false} />
        <Line dataKey="lower" name="Lower interval" stroke="#8467ad" strokeWidth={1} strokeDasharray="2 4" dot={false} connectNulls={false} isAnimationActive={false} />
        <Line dataKey="upper" name="Upper interval" stroke="#8467ad" strokeWidth={1} strokeDasharray="2 4" dot={false} connectNulls={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer> : <div className="empty-state">Not enough history yet</div>}
  </div>;
}
