import React, { useEffect, useState } from 'react';
import { Chart, registerables } from 'chart.js';
import { Line, Bar } from 'react-chartjs-2';
import { FiGrid, FiBarChart2, FiCpu, FiBell, FiFileText, FiSliders, FiSun, FiMoon, FiHome, FiBatteryCharging, FiZap, FiWifi } from 'react-icons/fi';

Chart.register(...registerables);
Chart.defaults.font.family = 'Poppins, sans-serif';
Chart.defaults.color = '#5b5f8a';
const API = window.location.port === '3000' ? 'http://localhost:5000/api' : '/api';
const TABS = [['Overview', FiGrid], ['IoT', FiWifi], ['Analytics', FiBarChart2], ['Forecast', FiCpu], ['Alerts', FiBell], ['Reports', FiFileText], ['Settings', FiSliders]];
const clock = t => t.slice(11, 16);
const opts = { animation: false, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false }, scales: { x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } } } };

const post = (path, body = {}) => fetch(API + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  .then(async r => { if (!r.ok) throw new Error((await r.json()).error); });

function Panel({ title, wide, children }) {
  return <section className={wide ? 'panel wide' : 'panel'}><h2>{title}</h2>{children}</section>;
}

function Trend({ h, k, label, color }) {
  return <div className="chart"><Line options={opts} data={{ labels: h.map(r => clock(r.ts)), datasets: [{ label, data: h.map(r => r[k]), borderColor: color, backgroundColor: color + '33', fill: true, pointRadius: 0, tension: .3 }] }} /></div>;
}

function Sky({ r }) {
  const hour = Number(r.ts.slice(11, 13)) + Number(r.ts.slice(14, 16)) / 60;
  const day = hour > 6 && hour < 18;
  const a = Math.PI * (((hour + (day ? -6 : 6)) % 12) / 12);
  return (
    <div className={`sky ${day ? r.weather : 'night'}`}>
      <svg viewBox="0 0 400 150" aria-hidden="true">
        <path d="M30 140 A170 120 0 0 1 370 140" fill="none" stroke="#fff" strokeOpacity=".5" strokeDasharray="3 7" />
        <circle cx={200 - 170 * Math.cos(a)} cy={140 - 120 * Math.sin(a)} r="17" fill={day ? '#ffd23f' : '#e8ecff'} />
      </svg>
      <div>
        <strong>{r.power == null ? 'No signal' : `${Math.round(r.power)} W`}</strong>
        <span>{clock(r.ts)} simulated time, {day ? r.weather : 'night'}</span>
      </div>
    </div>
  );
}

function Flow({ r }) {
  const nodes = [[FiSun, 'Solar', `${Math.round(r.power || 0)} W`, 'making', r.power > 0],
    [FiHome, 'Home', `${r.load} W`, 'using', true],
    [FiBatteryCharging, 'Battery', `${Math.round(r.soc)}%`, r.battery > 0 ? 'charging' : r.battery < 0 ? 'powering home' : 'idle', r.battery !== 0],
    [FiZap, 'Grid', `${Math.abs(Math.round(r.grid))} W`, r.grid > 0 ? 'buying' : r.grid < 0 ? 'selling' : 'idle', r.grid !== 0]];
  return <div className="flow">{nodes.map(([Icon, n, v, t, on]) => <div key={n} className={on ? 'on' : ''}><i><Icon /></i><b>{v}</b><span>{n}, {t}</span></div>)}</div>;
}

export default function App() {
  const [dark, setDark] = useState(() => localStorage.getItem('dark') === '1');
  useEffect(() => {
    document.body.dataset.dark = dark ? '1' : '';
    localStorage.setItem('dark', dark ? '1' : '0');
  }, [dark]);
  const [d, setD] = useState(null), [tab, setTab] = useState('Overview'), [error, setError] = useState('');
  const [pred, setPred] = useState(null), [range, setRange] = useState({ from: '', to: '' });

  useEffect(() => {
    let live = true, timer;
    const tick = async () => {
      try {
        const j = await (await fetch(API + '/dashboard/overview')).json();
        if (live) { setD(j); setError(e => (e.startsWith('Cannot') ? '' : e)); }
      } catch { if (live) setError('Cannot reach the backend. Run python app.py, then this page reconnects by itself.'); }
      if (live) timer = setTimeout(tick, 1000);
    };
    tick();
    return () => { live = false; clearTimeout(timer); };
  }, []);

  const today = d?.latest.ts.slice(0, 10);
  useEffect(() => {
    if (tab === 'Forecast') fetch(API + '/predictions').then(r => r.json()).then(setPred).catch(() => {});
  }, [tab, today]);

  if (!d) return <p className="loading">{error || 'Starting your solar plant…'}</p>;
  const { latest: r, history: h, settings: cfg, summary: s } = d;
  const send = (path, body) => post(path, body).then(() => setError('')).catch(e => setError(e.message));
  const set = body => send('/settings', body);
  const open = d.alerts.filter(a => a.active && !a.ack);
  const metrics = [['Energy today', (d.energy_wh / 1000).toFixed(2), 'kWh', 'orange'], ['Peak power', Math.round(s.peak_w), 'W', 'pink'],
    ['Voltage', r.voltage ?? '–', 'V', 'violet'], ['Current', r.current, 'A', 'blue'], ['Sunlight', r.irradiance, 'W/m²', 'teal'], ['Panel temperature', r.panel_temp, '°C', 'red']];
  const alertList = list => list.length ? <ul>{list.map(a => (
    <li key={a.id} className={a.severity}>
      <span><b>{a.message}</b>{a.ts.slice(0, 10)} {clock(a.ts)}, {a.severity}, {a.active ? (a.ack ? 'acknowledged' : 'active') : 'cleared by itself'}</span>
      {a.active && !a.ack && <button onClick={() => send(`/alerts/${a.id}/acknowledge`)}>Acknowledge</button>}
    </li>))}</ul> : <p>All clear. No faults right now.</p>;

  return (
    <div className="shell">
      <nav>
        <h1>SolarSense AI</h1>
        {TABS.map(([t, Icon]) => <button key={t} aria-current={tab === t} onClick={() => setTab(t)}><Icon /><span>{t}</span>{t === 'Alerts' && open.length > 0 && <em>{open.length}</em>}</button>)}
      </nav>
      <main>
        <header>
          <div><h2>{tab}</h2><p>Simulated plant, {cfg.capacity_w} W panel, {today}</p></div>
          <div className="actions"><button aria-label="Toggle dark mode" onClick={() => setDark(!dark)}>{dark ? <FiSun /> : <FiMoon />}</button>
          <button className="primary" onClick={() => set({ running: !cfg.running })}>{cfg.running ? 'Pause' : 'Resume'}</button></div>
        </header>
        {error && <p role="alert">{error}</p>}
        {tab === 'Overview' && <>
          <div className="hero">
            <Sky r={r} />
            <div className="metrics">{metrics.map(([n, v, u, c]) => <div key={n} className={c}><span>{n}</span><b>{v} <small>{u}</small></b></div>)}</div>
          </div>
          <div className="stats">
            {[['Money saved, all days', `₹${d.saved}`], ['CO₂ avoided, estimate', `${d.co2} kg`], ['System health', `${d.health}/100`]].map(([n, v]) => <div key={n} className="panel"><span>{n}</span><b>{v}</b></div>)}
          </div>
          <div className="grid"><Panel wide title="Live energy flow"><Flow r={r} /></Panel></div>
          <div className="grid">
            <Panel title="Power, last 24 hours"><Trend h={h} k="power" label="W" color="#ff8a00" /></Panel>
            <Panel title="Open alerts">{alertList(open.slice(0, 4))}</Panel>
          </div>
        </>}
        {tab === 'IoT' && <div className="grid">
          <Panel wide title="Data path: virtual sensor, MQTT broker, backend, dashboard">
            <p>{d.iot.mqtt ? `MQTT connected at ${d.iot.broker}` : 'MQTT not connected, readings are going directly to the backend'}</p>
            <p>{d.iot.device}: <b>{d.iot.online ? 'online' : 'offline'}</b>{d.iot.age != null && `, last message ${d.iot.age} s ago`}, {d.iot.messages} messages received</p>
            <button onClick={() => set({ device: !cfg.device })}>{cfg.device ? 'Disconnect virtual device' : 'Reconnect virtual device'}</button>
          </Panel>
          <Panel wide title={`Latest message on ${d.iot.topic}`}><pre>{d.iot.payload ? JSON.stringify(d.iot.payload, null, 2) : 'Waiting for the first message…'}</pre></Panel>
        </div>}
        {tab === 'Analytics' && <div className="grid">
          <Panel wide title={`Daily energy. Average daylight power ${s.average_daylight_w} W, performance ratio ${s.estimated_performance_ratio}%`}>
            <div className="chart"><Bar options={opts} data={{ labels: Object.keys(d.daily).map(x => x.slice(5)), datasets: [{ label: 'Wh', data: Object.values(d.daily), backgroundColor: '#7048e8', borderRadius: 4 }] }} /></div>
          </Panel>
          <Panel title="Voltage"><Trend h={h} k="voltage" label="V" color="#7048e8" /></Panel>
          <Panel title="Current"><Trend h={h} k="current" label="A" color="#1c7ed6" /></Panel>
          <Panel title="Sunlight"><Trend h={h} k="irradiance" label="W/m²" color="#0ca678" /></Panel>
          <Panel title="Panel temperature"><Trend h={h} k="panel_temp" label="°C" color="#e8384f" /></Panel>
        </div>}
        {tab === 'Forecast' && <div className="grid"><Panel wide title="Random Forest: predicted and simulated power">
          {pred?.available ? <>
            <p>Average error {pred.mae_w} W, R² {pred.r2}. The model retrains every simulated day. It is tested on simulated data only, so this is not real-world accuracy.</p>
            <div className="chart"><Line options={opts} data={{ labels: pred.actual.map((_, i) => i + 1), datasets: [{ label: 'Simulated W', data: pred.actual, borderColor: '#1c7ed6', pointRadius: 0 }, { label: 'Predicted W', data: pred.predicted, borderColor: '#e64980', pointRadius: 0 }] }} /></div>
          </> : <p>{pred?.reason || 'Training the model…'}</p>}
        </Panel></div>}
        {tab === 'Alerts' && <div className="grid"><Panel wide title="Fault history">{alertList(d.alerts)}</Panel></div>}
        {tab === 'Reports' && <div className="grid"><Panel wide title="Download a report">
          <p>Leave the dates empty to include everything.</p>
          {['from', 'to'].map(k => <label key={k}>{k === 'from' ? 'From' : 'To'}<input type="date" value={range[k]} onChange={e => setRange({ ...range, [k]: e.target.value })} /></label>)}
          {['csv', 'pdf'].map(f => <a key={f} href={`${API}/reports/${f}?from=${range.from}&to=${range.to}`}>Download {f.toUpperCase()}</a>)}
        </Panel></div>}
        {tab === 'Settings' && <div className="grid"><Panel wide title="Everything runs automatically. Change these only to experiment.">
          <label>Weather<select value={cfg.weather} onChange={e => set({ weather: e.target.value })}>{['auto', 'sunny', 'cloudy', 'rainy'].map(x => <option key={x} value={x}>{x === 'auto' ? 'Automatic' : x}</option>)}</select></label>
          <label>Speed<select value={cfg.speed} onChange={e => set({ speed: Number(e.target.value) })}><option value={0.5}>Slow</option><option value={1}>Normal</option><option value={4}>Fast</option></select></label>
          {[['capacity_w', 'Panel capacity (W)'], ['ambient', 'Average air temperature (°C)'], ['max_temp', 'Overheat alert (°C)'], ['tariff', 'Electricity price (₹ per kWh)'], ['battery_wh', 'Battery size (Wh)']].map(([k, n]) =>
            <label key={k}>{n}<input type="number" key={cfg[k]} defaultValue={cfg[k]} onBlur={e => Number(e.target.value) !== cfg[k] && set({ [k]: e.target.value })} /></label>)}
          <label>Simulated faults<input type="checkbox" checked={cfg.faults} onChange={e => set({ faults: e.target.checked })} /></label>
          <button onClick={() => send('/simulation/reset')}>Restart simulation</button>
          <p>Storage: {d.database ? 'MongoDB connected' : 'in memory (MongoDB not running)'}</p>
        </Panel></div>}
      </main>
    </div>
  );
}
