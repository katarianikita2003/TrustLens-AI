import { useEffect, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { Alert, Box, Button, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../lib/api";
import { DECISION, SEVERITY_COLOR } from "../lib/theme";
import { DecisionChip, PageHeader, RiskBar, Section, Stat, timeAgo } from "../components/common";

const DECISION_COLORS = { auto_approved: "#2e7d6b", approved: "#6fb3a2", auto_rejected: "#c62839", rejected: "#e27b86", pending_review: "#d9a21b" };

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    const load = () =>
      Promise.all([api.get("/stats"), api.get("/investigations", { params: { page_size: 8 } })])
        .then(([s, r]) => { setStats(s.data); setRecent(r.data.items); setError(null); })
        .catch(() => setError("Could not reach the API. Is the backend running?"));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  const pie = stats ? Object.entries(stats.decisions).filter(([, v]) => v).map(([k, v]) => ({ name: DECISION[k].label, key: k, value: v })) : [];
  const sev = stats ? Object.entries(stats.severity).map(([k, v]) => ({ name: k, value: v })) : [];

  return (
    <>
      <PageHeader
        title="Trust & Safety overview"
        subtitle="Every product listing is screened by six AI agents. Clear cases are decided automatically; grey-zone cases go to a human reviewer with the evidence attached."
        action={<Button variant="contained" size="large" startIcon={<AddIcon />} component={RouterLink} to="/investigate">Investigate a listing</Button>}
      />
      {error && <Alert severity="error" sx={{ mb: 3 }}>{error}</Alert>}

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(3, 1fr)", lg: "repeat(6, 1fr)" }, mb: 3 }}>
        <Stat label="Listings screened" value={stats?.total} />
        <Stat label="Violations found" value={stats?.violations} color="error.main" />
        <Stat label="Awaiting review" value={stats?.pending_review} color="warning.main" hint="grey-zone cases" />
        <Stat label="Automation rate" value={stats ? `${stats.automation_rate}%` : null} hint="decided without a human" />
        <Stat label="Reviewer–AI agreement" value={stats?.ai_agreement_rate != null ? `${stats.ai_agreement_rate}%` : "–"} hint={`${stats?.reviews ?? 0} human reviews`} />
        <Stat label="Avg. pipeline time" value={stats?.avg_duration_ms != null ? (stats.avg_duration_ms < 1000 ? `${stats.avg_duration_ms} ms` : `${(stats.avg_duration_ms / 1000).toFixed(1)}s`) : null} hint="6 agents end to end" />
      </Box>

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "2fr 1fr" }, mb: 2 }}>
        <Section title="Screening volume" subtitle="Listings vs. violations, last 14 days">
          <Box sx={{ height: 250 }}>
            <ResponsiveContainer>
              <AreaChart data={stats?.trend || []} margin={{ left: -20, right: 8 }}>
                <defs>
                  <linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#3b3fd8" stopOpacity={0.25} /><stop offset="100%" stopColor="#3b3fd8" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid stroke="#eef0f6" vertical={false} />
                <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Area type="monotone" dataKey="total" name="Screened" stroke="#3b3fd8" fill="url(#g1)" strokeWidth={2} />
                <Area type="monotone" dataKey="violations" name="Violations" stroke="#c62839" fill="transparent" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </Box>
        </Section>
        <Section title="Decision mix" subtitle="Automated vs. human outcomes">
          <Box sx={{ height: 180 }}>
            <ResponsiveContainer>
              <PieChart>
                <Pie data={pie} dataKey="value" innerRadius={50} outerRadius={80} paddingAngle={2}>
                  {pie.map((p) => <Cell key={p.key} fill={DECISION_COLORS[p.key]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </Box>
          <Stack spacing={0.5}>
            {pie.map((p) => (
              <Stack key={p.key} direction="row" justifyContent="space-between">
                <Stack direction="row" spacing={1} alignItems="center"><Box sx={{ width: 10, height: 10, borderRadius: 1, bgcolor: DECISION_COLORS[p.key] }} /><Typography variant="body2">{p.name}</Typography></Stack>
                <Typography variant="body2" fontWeight={700}>{p.value}</Typography>
              </Stack>
            ))}
          </Stack>
        </Section>
      </Box>

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr 2fr" } }}>
        <Section title="Risk severity">
          <Box sx={{ height: 220 }}>
            <ResponsiveContainer>
              <BarChart data={sev} margin={{ left: -24 }}>
                <CartesianGrid stroke="#eef0f6" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" name="Listings" radius={[6, 6, 0, 0]}>{sev.map((s) => <Cell key={s.name} fill={SEVERITY_COLOR[s.name]} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </Box>
        </Section>
        <Section title="Most violated policies">
          <Stack spacing={1.5}>
            {(stats?.top_policies || []).map((p) => (
              <Box key={p.policy}>
                <Stack direction="row" justifyContent="space-between"><Typography variant="body2">{p.policy}</Typography><Typography variant="body2" fontWeight={700}>{p.count}</Typography></Stack>
                <Box sx={{ height: 5, bgcolor: "#eceef5", borderRadius: 3, mt: 0.5 }}><Box sx={{ height: "100%", borderRadius: 3, bgcolor: "primary.main", width: `${(100 * p.count) / Math.max(...stats.top_policies.map((x) => x.count))}%` }} /></Box>
              </Box>
            ))}
            {stats && !stats.top_policies.length && <Typography color="text.secondary">No violations yet.</Typography>}
          </Stack>
        </Section>
        <Section title="Latest investigations" action={<Button component={RouterLink} to="/queue">View all</Button>}>
          <Table size="small">
            <TableHead><TableRow><TableCell>Listing</TableCell><TableCell>Risk</TableCell><TableCell>Outcome</TableCell></TableRow></TableHead>
            <TableBody>
              {recent.map((i) => (
                <TableRow key={i.id} hover sx={{ cursor: "pointer" }} onClick={() => navigate(`/investigations/${i.id}`)}>
                  <TableCell sx={{ maxWidth: 260 }}>
                    <Typography variant="body2" fontWeight={600} noWrap>{i.title}</Typography>
                    <Typography variant="caption" color="text.secondary">#{i.id} · {timeAgo(i.created_at)}</Typography>
                  </TableCell>
                  <TableCell><RiskBar score={i.risk_score} /></TableCell>
                  <TableCell><DecisionChip decision={i.decision} status={i.status} /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Section>
      </Box>
    </>
  );
}
