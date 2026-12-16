import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Box, Button, Chip, InputAdornment, MenuItem, Paper, Stack, Tab, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, Tabs, TextField, Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import DownloadIcon from "@mui/icons-material/Download";
import ImageOutlinedIcon from "@mui/icons-material/ImageOutlined";
import api from "../lib/api";
import { DecisionChip, PageHeader, RiskBar, SeverityChip, timeAgo } from "../components/common";

const TABS = [
  { key: "pending_review", label: "Needs review" },
  { key: "auto_rejected,rejected", label: "Rejected" },
  { key: "auto_approved,approved", label: "Approved" },
  { key: "", label: "All" },
];

export default function Queue() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") ?? "pending_review";
  const batch = params.get("batch");
  const [q, setQ] = useState("");
  const [severity, setSeverity] = useState("");
  const [sort, setSort] = useState("risk");
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(20);
  const [data, setData] = useState({ items: [], total: 0 });
  const navigate = useNavigate();

  useEffect(() => {
    const p = { page: page + 1, page_size: size, sort };
    if (tab) p.decision = tab;
    if (q) p.q = q;
    if (severity) p.severity = severity;
    if (batch) p.batch_id = batch;
    const load = () => api.get("/investigations", { params: p }).then((r) => setData(r.data));
    const t0 = setTimeout(load, q ? 250 : 0); // debounce search typing
    const t = setInterval(load, 8000);
    return () => { clearTimeout(t0); clearInterval(t); };
  }, [tab, q, severity, sort, page, size, batch]);

  const exportCsv = () => {
    const rows = [["id", "title", "decision", "risk_score", "severity", "confidence", "primary_policy", "created_at"],
      ...data.items.map((i) => [i.id, i.title, i.decision, i.risk_score, i.severity, i.confidence, i.primary_policy, i.created_at])];
    const csv = rows.map((r) => r.map((c) => `"${String(c ?? "").replaceAll('"', '""')}"`).join(",")).join("\n");
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([csv], { type: "text/csv" })), download: "trustlens-investigations.csv" });
    a.click();
  };

  return (
    <>
      <PageHeader title="Review queue" subtitle="Grey-zone cases, sorted by risk, so reviewers spend time where it matters most."
        action={<Button startIcon={<DownloadIcon />} onClick={exportCsv}>Export CSV</Button>} />
      {batch && <Chip label={`Batch #${batch}`} onDelete={() => { params.delete("batch"); setParams(params); }} sx={{ mb: 2 }} />}
      <Paper>
        <Tabs value={tab} onChange={(_, v) => { params.set("tab", v); setParams(params); setPage(0); }} sx={{ px: 2, borderBottom: 1, borderColor: "divider" }}>
          {TABS.map((t) => <Tab key={t.key} value={t.key} label={t.label} />)}
        </Tabs>
        <Stack direction={{ xs: "column", md: "row" }} spacing={2} sx={{ p: 2 }}>
          <TextField size="small" placeholder="Search title or policy" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} sx={{ flex: 1 }}
            InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon /></InputAdornment> }} />
          <TextField size="small" select label="Severity" value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(0); }} sx={{ minWidth: 150 }}>
            <MenuItem value="">Any</MenuItem>{["Critical", "High", "Medium", "Low"].map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
          </TextField>
          <TextField size="small" select label="Sort" value={sort} onChange={(e) => setSort(e.target.value)} sx={{ minWidth: 150 }}>
            <MenuItem value="risk">Highest risk</MenuItem><MenuItem value="newest">Newest</MenuItem><MenuItem value="oldest">Oldest</MenuItem>
          </TextField>
        </Stack>
        <TableContainer>
          <Table>
            <TableHead>
              <TableRow><TableCell>#</TableCell><TableCell>Listing</TableCell><TableCell>Main policy</TableCell><TableCell>Risk</TableCell><TableCell>Severity</TableCell><TableCell>Confidence</TableCell><TableCell>Outcome</TableCell><TableCell>Submitted</TableCell></TableRow>
            </TableHead>
            <TableBody>
              {data.items.map((i) => (
                <TableRow key={i.id} hover sx={{ cursor: "pointer" }} onClick={() => navigate(`/investigations/${i.id}`)}>
                  <TableCell>{i.id}</TableCell>
                  <TableCell sx={{ maxWidth: 340 }}>
                    <Stack direction="row" spacing={1} alignItems="center">
                      {i.has_image && <ImageOutlinedIcon fontSize="small" color="action" />}
                      <Typography variant="body2" fontWeight={600} noWrap>{i.title}</Typography>
                    </Stack>
                    {i.category && <Typography variant="caption" color="text.secondary">{i.category}</Typography>}
                  </TableCell>
                  <TableCell><Typography variant="body2" color={i.primary_policy ? "text.primary" : "text.secondary"}>{i.primary_policy || "–"}</Typography></TableCell>
                  <TableCell><RiskBar score={i.risk_score} /></TableCell>
                  <TableCell><SeverityChip severity={i.severity} /></TableCell>
                  <TableCell>{i.confidence != null ? `${i.confidence}%` : "–"}</TableCell>
                  <TableCell><DecisionChip decision={i.decision} status={i.status} /></TableCell>
                  <TableCell><Typography variant="body2" color="text.secondary" noWrap>{timeAgo(i.created_at)}</Typography></TableCell>
                </TableRow>
              ))}
              {data.items.length === 0 && (
                <TableRow><TableCell colSpan={8}><Box sx={{ py: 6, textAlign: "center", color: "text.secondary" }}>{tab === "pending_review" ? "Queue is clear. Nothing waiting for review 🎉" : "No investigations match these filters."}</Box></TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination component="div" count={data.total} page={page} rowsPerPage={size} rowsPerPageOptions={[10, 20, 50]}
          onPageChange={(_, p) => setPage(p)} onRowsPerPageChange={(e) => { setSize(+e.target.value); setPage(0); }} />
      </Paper>
    </>
  );
}
