# BridgeGuard — UI/UX Design Document

**Version:** 1.0  
**Date:** 2026-05-22  
**Framework:** Next.js 14 + Tailwind CSS + shadcn/ui + Recharts  
**Domain:** Cross-chain bridge security monitoring

---

## 1. Design Identity

### 1.1 Brand

- **Name:** BridgeGuard
- **Icon:** Shield with bridge arch silhouette
- **Tagline:** *Real-time security for the bridges that hold DeFi together*

### 1.2 Color Palette

```css
:root {
  /* Primary — Surveillance Blue */
  --primary: #1E40AF;           /* Deep blue — trust, security */
  --primary-hover: #2563EB;
  --primary-muted: #1E3A8A;
  --primary-light: #DBEAFE;

  /* Accent — Alert Amber */
  --accent: #D97706;            /* Amber — caution, monitoring */
  --accent-hover: #F59E0B;
  --accent-muted: #B45309;

  /* Semantic — Bridge Status */
  --safe: #059669;              /* Green — bridge operating normally */
  --safe-bg: #D1FAE5;
  --warning: #D97706;           /* Amber — anomaly detected */
  --warning-bg: #FEF3C7;
  --danger: #DC2626;            /* Red — exploit/critical alert */
  --danger-bg: #FEE2E2;
  --unknown: #6B7280;           /* Gray — chain data unavailable */
  --unknown-bg: #F3F4F6;

  /* Background */
  --bg-primary: #0F172A;        /* Slate 900 — dark dashboard */
  --bg-secondary: #1E293B;      /* Slate 800 — cards */
  --bg-tertiary: #334155;       /* Slate 700 — sidebar */
  --text-primary: #F8FAFC;
  --text-secondary: #94A3B8;
  --text-muted: #64748B;

  /* Chain-specific colors */
  --chain-ethereum: #627EEA;
  --chain-arbitrum: #28A0F0;
  --chain-optimism: #FF0420;
  --chain-polygon: #8247E5;
  --chain-bsc: #F0B90B;
  --chain-avalanche: #E84142;
}
```

### 1.3 Typography

| Element | Font | Size | Weight |
|---------|------|------|--------|
| H1 (Dashboard title) | Inter | 32px | 700 |
| H2 (Section header) | Inter | 24px | 600 |
| H3 (Card title) | Inter | 18px | 600 |
| Body | Inter | 14px | 400 |
| Monospace (addresses, tx hashes) | JetBrains Mono | 13px | 400 |
| Metric value | Inter | 36px | 700 |
| Alert title | Inter | 16px | 700 |

---

## 2. Layout Architecture

### 2.1 Main Layout

```
┌──────────────────────────────────────────────────────────────┐
│  🛡️ BridgeGuard          🔴 Live    ⚙️ Settings   👤 Admin  │
├────────────┬─────────────────────────────────────────────────┤
│            │                                                 │
│ 📊 Overview│  Page Content Area                              │
│            │  ┌─────────────────────────────────────────┐   │
│ 🔴 Live    │  │                                         │   │
│   Monitor  │  │  Dynamic content based on active page   │   │
│            │  │                                         │   │
│ ⚠️ Alerts  │  └─────────────────────────────────────────┘   │
│            │                                                 │
│ 📈 Analytics│                                                │
│            │                                                 │
│ 🔗 Chains  │                                                 │
│            │                                                 │
│ 📋 Reports │                                                 │
│            │                                                 │
│ ⚙️ Settings│                                                 │
│            │                                                 │
├────────────┴─────────────────────────────────────────────────┤
│  Status: Monitoring 5 chains · 847 tx/min · Last alert: 2m  │
└──────────────────────────────────────────────────────────────┘
```

### 2.2 Navigation Items

| Icon | Label | Route | Description |
|------|-------|-------|-------------|
| 📊 | Overview | `/` | Dashboard with key metrics |
| 🔴 | Live Monitor | `/monitor` | Real-time transaction stream |
| ⚠️ | Alerts | `/alerts` | Alert history and management |
| 📈 | Analytics | `/analytics` | Historical data and trends |
| 🔗 | Chains | `/chains` | Per-chain bridge status |
| 📋 | Reports | `/reports` | Incident reports and exports |
| ⚙️ | Settings | `/settings` | Thresholds, notifications, API keys |

---

## 3. Page Designs

### 3.1 Dashboard Overview (`/`)

```
┌──────────────────────────────────────────────────────────────┐
│  📊 Dashboard Overview                        Last 24 hours ▼│
├────────┬────────┬────────┬────────┬──────────────────────────┤
│ Bridges│  Txns  │ Alerts │ Volume │                          │
│  12    │ 45,892 │   7    │ $2.1B  │  Risk Distribution       │
│ Active │  24h   │  Open  │  24h   │  ┌─────────────────┐    │
│ ✅     │ ↑ 12%  │ ⚠️     │ ↑ 8%   │  │  🟢 Low: 94.2%  │    │
│        │        │        │        │  │  🟡 Med:  4.6%  │    │
│        │        │        │        │  │  🔴 High: 1.2%  │    │
│        │        │        │        │  └─────────────────┘    │
├────────┴────────┴────────┴────────┤                          │
│                                    │  Agent Pipeline Health  │
│  Transaction Volume (24h)          │  ┌─────────────────┐    │
│  ▁▂▃▅▇▆▅▃▂▁▂▃▅▇█▇▆▅▃▂▁          │  │ Monitor: ✅ OK   │    │
│  ──────────────────────────        │  │ Detector: ✅ OK  │    │
│  $150M  $200M  $250M  $300M       │  │ Scorer: ✅ OK    │    │
│                                    │  │ Reporter: ✅ OK  │    │
├────────────────────────────────────┤  └─────────────────┘    │
│  Recent Critical Alerts            │                          │
│  ┌─────────────────────────────┐   │  Chain Status            │
│  │ 🔴 CRITICAL  2 min ago      │   │  ETH: ✅  BSC: ✅        │
│  │ Wormhole → Polygon $4.2M    │   │  ARB: ✅  OPT: ✅        │
│  │ Unusual withdrawal pattern  │   │  AVAX: ⚠️  POLY: ✅     │
│  ├─────────────────────────────┤   │                          │
│  │ 🟡 WARNING   8 min ago      │   │                          │
│  │ LayerZero → Arbitrum $890K  │   │                          │
│  │ Sender age < 24h            │   │                          │
│  └─────────────────────────────┘   │                          │
└────────────────────────────────────┴──────────────────────────┘
```

**Components:**
- `MetricCard` — 4 top-level KPIs with trend indicators
- `VolumeChart` — Area chart showing 24h transaction volume by bridge
- `AlertList` — Recent alerts with severity color coding
- `ChainStatusGrid` — Status dots for each monitored chain
- `PipelineHealth` — Agent pipeline status indicators
- `RiskDistribution` — Donut chart of risk score distribution

---

### 3.2 Live Monitor (`/monitor`)

```
┌──────────────────────────────────────────────────────────────┐
│  🔴 Live Transaction Monitor           [All Chains ▼] [Pause]│
├──────────────────────────────────────────────────────────────┤
│  🟢 Streaming 847 tx/min  ·  Agent 1: 847  Agent 2: 102     │
│     Agent 3: 26  Agent 4: 4                                  │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌───────┬────────┬────────┬─────────┬────────┬────┬───────┐│
│  │ Time  │ Bridge │ Route  │ Amount  │ Sender │Risk│ Status││
│  ├───────┼────────┼────────┼─────────┼────────┼────┼───────┤│
│  │ 14:23 │ 🌉 WH  │ETH→POL │ $2.4M   │0x8f3.. │ 92 │🔴 HIGH││
│  │ 14:23 │ 🌉 LZ  │ARB→OPT │ $180K   │0x1a7.. │ 12 │🟢 LOW ││
│  │ 14:22 │ 🌉 AC  │ETH→ARB │ $5.2M   │0x4c9.. │  8 │🟢 LOW ││
│  │ 14:22 │ 🌉 WH  │BSC→ETH │ $890K   │0x2d1.. │ 67 │🟡 MED ││
│  │ 14:21 │ 🌉 LZ  │POL→ETH │ $340K   │0x9e5.. │  5 │🟢 LOW ││
│  │ 14:21 │ 🌉 WH  │ETH→AVAX│ $1.1M   │0x6b8.. │ 45 │🟡 MED ││
│  └───────┴────────┴────────┴─────────┴────────┴────┴───────┘│
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Selected: 0x8f3..a2d  ──── Pipeline Detail           │   │
│  │                                                      │   │
│  │ Agent 1 (Monitor): ✅ Normalized in 45ms             │   │
│  │   └─ Features: 24h_vol=$12M, sender_age=3d,          │   │
│  │      gas_spike=2.1x                                  │   │
│  │ Agent 2 (Detector): ⚠️ ANOMALY FLAGGED               │   │
│  │   └─ "Withdrawal volume 3.2x above 24h baseline"    │   │
│  │ Agent 3 (Scorer): 🔴 Risk: 92/100                    │   │
│  │   └─ "Sender recently funded from Tornado Cash"      │   │
│  │ Agent 4 (Reporter): 📤 Alert dispatched              │   │
│  │   └─ Telegram ✅  Dashboard ✅  Webhook ✅            │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

**Components:**
- `TransactionTable` — Real-time scrolling table with WebSocket updates
- `PipelineDetail` — Expandable row showing 4-agent processing trace
- `ChainFilter` — Multi-select chain filter dropdown
- `StreamControls` — Pause/resume, speed indicator
- `RiskBadge` — Color-coded risk level (green/yellow/red)

---

### 3.3 Alerts (`/alerts`)

```
┌──────────────────────────────────────────────────────────────┐
│  ⚠️ Alerts                           [Filter ▼] [Export CSV] │
├──────────────────────────────────────────────────────────────┤
│  🔴 Critical (2)  🟡 Warning (5)  🔵 Info (23)  ✅ Resolved │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ 🔴 CRITICAL — Wormhole ETH→POL $4.2M                 │   │
│  │ 14:23 UTC · Risk Score: 92/100                       │   │
│  │                                                      │   │
│  │ Tx: 0x8f3a...2d4b  │  Block: 18,234,567             │   │
│  │ Sender: 0x8f3a...2d4b (age: 3 days)                 │   │
│  │                                                      │   │
│  │ Agent Findings:                                      │   │
│  │ ├─ Monitor: Unusual 24h volume ($12M vs $2M avg)    │   │
│  │ ├─ Detector: 3.2x baseline deviation                │   │
│  │ ├─ Scorer: Tornado Cash exposure, new sender        │   │
│  │ └─ Reporter: Dispatched to Telegram, Dashboard      │   │
│  │                                                      │   │
│  │ [Mark Resolved] [Escalate] [View Full Report]        │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ 🟡 WARNING — LayerZero ARB→OPT $890K                 │   │
│  │ 14:15 UTC · Risk Score: 67/100                       │   │
│  │                                                      │   │
│  │ Tx: 0x1a7c...9e3f  │  Sender age: < 24 hours        │   │
│  │ Agent Findings:                                      │   │
│  │ ├─ Detector: First-time sender with large amount    │   │
│  │ └─ Scorer: Moderate risk, no sanctions hit          │   │
│  │                                                      │   │
│  │ [Mark Resolved] [Escalate] [View Full Report]        │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

**Components:**
- `AlertCard` — Expandable alert with full agent pipeline trace
- `SeverityTabs` — Filter by critical/warning/info/resolved
- `AlertActions` — Resolve, escalate, export buttons
- `AgentTrace` — Collapsible agent-by-agent findings

---

### 3.4 Analytics (`/analytics`)

```
┌──────────────────────────────────────────────────────────────┐
│  📈 Analytics                    [7d ▼] [30d] [90d] [Custom]│
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  Alert Volume by Severity                           ▲ Alerts │
│  ┌─────────────────────────────────────────────┐   │        │
│  │  🔴 ██                                        │  20       │
│  │  🟡 ████████                                  │  15       │
│  │  🔵 ████████████████████████                  │  10       │
│  │     ──────────────────────────────            │   5       │
│  │     Mon  Tue  Wed  Thu  Fri  Sat  Sun         │   0       │
│  └─────────────────────────────────────────────┘            │
│                                                              │
│  Top Targeted Bridges         Top Risk Chains                │
│  ┌──────────────────────┐    ┌──────────────────────┐       │
│  │ 1. Wormhole    42%   │    │ 1. Ethereum   38%    │       │
│  │ 2. LayerZero   28%   │    │ 2. Polygon    24%    │       │
│  │ 3. Across      18%   │    │ 3. BSC        18%    │       │
│  │ 4. Synapse     12%   │    │ 4. Avalanche  12%    │       │
│  └──────────────────────┘    └──────────────────────┘       │
│                                                              │
│  Agent Pipeline Performance                                  │
│  ┌─────────────────────────────────────────────┐            │
│  │ Agent 1 (Monitor):  avg 45ms  · 847/day     │            │
│  │ Agent 2 (Detector): avg 1.2s  · 102/day     │            │
│  │ Agent 3 (Scorer):   avg 800ms · 26/day      │            │
│  │ Agent 4 (Reporter): avg 600ms · 4/day       │            │
│  │ Pipeline total:     avg 2.8s  · $0.42/day    │            │
│  └─────────────────────────────────────────────┘            │
└──────────────────────────────────────────────────────────────┘
```

**Components:**
- `SeverityChart` — Stacked bar chart of alerts by severity over time
- `BridgeRanking` — Ranked list of most targeted bridges
- `ChainRiskMap` — Heatmap of risk by chain
- `AgentPerformance` — Latency and throughput per agent
- `DateRangePicker` — 7d/30d/90d/custom range selector

---

### 3.5 Chain Status (`/chains`)

```
┌──────────────────────────────────────────────────────────────┐
│  🔗 Chain Status                                             │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ ⬡ Ethereum       │  │ 🔷 Arbitrum      │                 │
│  │ Status: ✅ Online │  │ Status: ✅ Online │                 │
│  │ Bridges: 4       │  │ Bridges: 3       │                 │
│  │ TPS: 15.2        │  │ TPS: 42.8        │                 │
│  │ Last block: 18.2M│  │ Last block: 124M │                 │
│  │ Alerts (24h): 3  │  │ Alerts (24h): 1  │                 │
│  └──────────────────┘  └──────────────────┘                 │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ 🟣 Polygon       │  │ 🟡 BSC           │                 │
│  │ Status: ✅ Online │  │ Status: ✅ Online │                 │
│  │ Bridges: 3       │  │ Bridges: 2       │                 │
│  │ TPS: 38.5        │  │ TPS: 22.1        │                 │
│  │ Last block: 52M  │  │ Last block: 38M  │                 │
│  │ Alerts (24h): 2  │  │ Alerts (24h): 1  │                 │
│  └──────────────────┘  └──────────────────┘                 │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ 🔴 Avalanche     │  │ 🔵 Optimism      │                 │
│  │ Status: ⚠️ Degraded│  │ Status: ✅ Online│                 │
│  │ Bridges: 2       │  │ Bridges: 2       │                 │
│  │ TPS: 8.3 (slow)  │  │ TPS: 18.7        │                 │
│  │ Last block: 42M  │  │ Last block: 118M │                 │
│  │ Alerts (24h): 4  │  │ Alerts (24h): 0  │                 │
│  └──────────────────┘  └──────────────────┘                 │
└──────────────────────────────────────────────────────────────┘
```

**Components:**
- `ChainCard` — Status card per chain with bridge count, TPS, alerts
- `ChainGrid` — Responsive grid of chain cards
- `StatusDot` — Green/yellow/red status indicator
- `ChainDetail` — Expandable view with bridge list and recent events

---

### 3.6 Settings (`/settings`)

```
┌──────────────────────────────────────────────────────────────┐
│  ⚙️ Settings                                                 │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  Detection Thresholds                                        │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Anomaly Score Threshold    [====●======]  50         │   │
│  │ Risk Alert Threshold       [=======●===]  70         │   │
│  │ Volume Spike Multiplier    [===●=======]  2.5x       │   │
│  │ Sender Age Minimum         [====●======]  24 hours   │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  Notification Channels                                       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ ✅ Telegram  ·  @bridgeguard_alerts                   │   │
│  │ ✅ Webhook   ·  https://hooks.example.com/bridge      │   │
│  │ ☐ Email     ·  [Configure]                            │   │
│  │ ☐ Discord   ·  [Configure]                            │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  Monitored Chains                                            │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ ✅ Ethereum Mainnet    RPC: https://eth.llamarpc.com  │   │
│  │ ✅ Arbitrum One        RPC: https://arb1.arbitrum/... │   │
│  │ ✅ Optimism            RPC: https://mainnet.optimism..│   │
│  │ ✅ Polygon             RPC: https://polygon-rpc.com   │   │
│  │ ✅ BSC                 RPC: https://bsc-dataseed.bnb  │   │
│  │ ✅ Avalanche C-Chain   RPC: https://api.avax.network  │   │
│  │ [+ Add Chain]                                          │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  MiMo API Configuration                                      │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ API Key:  ••••••••••••mimo                             │   │
│  │ Model:    mimo-v2.5 (primary)  mimo-100t (deep score) │   │
│  │ Rate:     100 req/min                                  │   │
│  │ Tokens:   5,000,000/day budget                         │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

**Components:**
- `ThresholdSlider` — Range input for detection thresholds
- `NotificationToggle` — Enable/disable notification channels
- `ChainConfig` — Chain list with RPC URL configuration
- `APIConfig` — MiMo API key and model settings

---

## 4. Component Library

### 4.1 Bridge-Specific Components

| Component | Description | Used In |
|-----------|-------------|---------|
| `BridgeIcon` | Icon for bridge protocol (Wormhole, LayerZero, etc.) | All pages |
| `ChainBadge` | Colored badge with chain name and icon | Monitor, Chains |
| `RiskScore` | Circular gauge 0-100 with color coding | Alerts, Monitor |
| `PipelineTrace` | 4-step agent pipeline visualization | Monitor, Alerts |
| `AlertCard` | Expandable alert with severity, findings, actions | Alerts |
| `TransactionRow` | Table row with bridge, route, amount, risk | Monitor |
| `VolumeChart` | Area/line chart for transaction volume | Dashboard, Analytics |
| `MetricCard` | KPI card with value, trend, icon | Dashboard |
| `ChainStatusCard` | Card showing chain health and stats | Chains |
| `AgentHealthDot` | Green/yellow/red dot for agent status | Dashboard |

### 4.2 Risk Score Visualization

```
Risk Score: 92/100
┌──────────────────────────────────┐
│  ██████████████████████████░░░░  │  🔴 CRITICAL
│  0     25     50     75    100   │
│  ──────┼──────┼──────┼──────    │
│  LOW   │ MED  │ HIGH │ CRIT     │
└──────────────────────────────────┘
```

- **0-25:** Green — Low risk, normal activity
- **26-50:** Blue — Informational, worth noting
- **51-75:** Yellow/Amber — Warning, investigate
- **76-100:** Red — Critical, immediate action required

### 4.3 Pipeline Trace Visualization

```
Transaction Pipeline — 0x8f3a...2d4b
┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
│  Monitor   │──▶│  Detector  │──▶│   Scorer   │──▶│  Reporter  │
│  ✅ 45ms   │   │  ⚠️ 1.2s   │   │  🔴 800ms  │   │  📤 600ms  │
│  Determin. │   │  LLM       │   │  LLM       │   │  LLM       │
└────────────┘   └────────────┘   └────────────┘   └────────────┘
     │                │                │                │
  Normalized      Anomaly          Risk:92         Alert sent
  tx + features   flagged          Tornado link    to Telegram
```

---

## 5. Data Visualization

### 5.1 Chart Types

| Chart | Library | Use Case |
|-------|---------|----------|
| Volume Area Chart | Recharts | 24h/7d transaction volume by bridge |
| Alert Bar Chart | Recharts | Alert count by severity over time |
| Risk Distribution | Recharts (Pie) | Percentage of low/med/high/critical |
| Chain Heatmap | Custom SVG | Risk concentration by chain |
| Pipeline Flow | Custom SVG | Agent processing visualization |

### 5.2 Real-Time Updates

- **WebSocket** for live transaction stream (monitor page)
- **Polling** (30s) for dashboard metrics
- **Polling** (60s) for analytics charts
- **Push** for critical alerts (WebSocket + notification)

---

## 6. Responsive Design

| Breakpoint | Layout | Sidebar |
|------------|--------|---------|
| < 768px (Mobile) | Single column, stacked cards | Bottom tab bar |
| 768-1024px (Tablet) | Two column grid | Collapsed icon-only |
| > 1024px (Desktop) | Full dashboard layout | Expanded with labels |

### 6.1 Mobile — Live Monitor

```
┌──────────────────────┐
│ 🛡️ BridgeGuard   ⚙️ │
├──────────────────────┤
│ 🔴 Live · 847 tx/min│
├──────────────────────┤
│ 🌉 Wormhole ETH→POL │
│ $2.4M · 0x8f3a...   │
│ Risk: 🔴 92          │
├──────────────────────┤
│ 🌉 LZ ARB→OPT       │
│ $180K · 0x1a7c...   │
│ Risk: 🟢 12          │
├──────────────────────┤
│ 📊  🔴  📈  ⚙️      │
└──────────────────────┘
```

---

## 7. Accessibility

- **Contrast:** All text meets WCAG AA (4.5:1 minimum)
- **Color-blind safe:** Risk levels use icons (✅⚠️🔴) in addition to color
- **Keyboard navigation:** Full tab order, Enter to expand, Escape to close
- **Screen reader:** All charts have text alternatives
- **Focus indicators:** 2px blue outline on all interactive elements

---

## 8. Animation & Transitions

| Element | Animation | Duration |
|---------|-----------|----------|
| New transaction row | Slide in from top | 200ms ease-out |
| Alert card expand | Height transition | 300ms ease-in-out |
| Risk score change | Number counter animation | 500ms |
| Chain status change | Color crossfade | 400ms |
| Page transition | Fade + slide | 250ms |
| Loading skeleton | Shimmer pulse | 1.5s infinite |

---

## 9. Implementation Notes

### 9.1 Tech Stack

```
Frontend:
├── Next.js 14 (App Router)
├── Tailwind CSS 3.4
├── shadcn/ui (components)
├── Recharts (charts)
├── Zustand (state management)
├── TanStack Query (data fetching)
└── WebSocket (real-time updates)

API:
├── FastAPI (backend)
├── WebSocket endpoint for live stream
├── REST endpoints for historical data
└── SQLite for token tracking
```

### 9.2 Key Routes

```
/                          → Dashboard overview
/monitor                   → Live transaction monitor
/alerts                    → Alert management
/analytics                 → Historical analytics
/chains                    → Per-chain status
/reports                   → Incident reports
/settings                  → Configuration
/api/ws/transactions       → WebSocket for live stream
/api/alerts                → REST for alerts
/api/analytics             → REST for analytics data
/api/chains                → REST for chain status
```

---

*Design document generated for BridgeGuard — MiMo 100T Grant Application*
