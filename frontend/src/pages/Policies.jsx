import { useEffect, useRef, useState } from "react";
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Chip, IconButton, InputAdornment, MenuItem, Stack, TextField, Typography } from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import SearchIcon from "@mui/icons-material/Search";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import api, { errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { PageHeader, Section, SeverityChip } from "../components/common";

export default function Policies() {
  const { user } = useAuth();
  const [docs, setDocs] = useState([]);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState(null);
  const [severity, setSeverity] = useState("Medium");
  const [msg, setMsg] = useState(null);
  const fileRef = useRef();

  const load = () => api.get("/policies").then((r) => setDocs(r.data));
  useEffect(() => { load(); }, []);

  const search = async (e) => {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setHits((await api.get("/policies/search", { params: { q } })).data);
  };

  const upload = async (file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("severity", severity);
    try {
      const { data } = await api.post("/policies/upload", fd);
      setMsg({ type: "success", text: `Indexed "${data.name}" into ${data.chunks} chunks. It is searchable immediately.` });
      load();
    } catch (e) { setMsg({ type: "error", text: errorMessage(e) }); }
    fileRef.current.value = "";
  };

  return (
    <>
      <PageHeader title="Policy knowledge base"
        subtitle="The retrieval agent grounds every decision in these policies. Upload your own policy PDF and the next investigation will use it: no retraining needed." />
      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" }, mb: 2 }}>
        <Section title="Test the retriever" subtitle="See which policies a listing would pull in (BM25, plus embeddings when an API key is set)">
          <Box component="form" onSubmit={search}>
            <TextField fullWidth size="small" placeholder="e.g. homemade pickle sold without licence" value={q} onChange={(e) => setQ(e.target.value)}
              InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon /></InputAdornment>, endAdornment: <Button type="submit">Search</Button> }} />
          </Box>
          {hits && (
            <Stack spacing={1} sx={{ mt: 2 }}>
              {hits.length === 0 && <Typography color="text.secondary">No matching policies.</Typography>}
              {hits.map((h, i) => (
                <Stack key={h.code} direction="row" spacing={1} alignItems="center">
                  <Typography variant="body2" sx={{ width: 18 }}>{i + 1}.</Typography><Chip size="small" label={h.code} />
                  <Typography variant="body2" sx={{ flex: 1 }}>{h.title}</Typography>
                  <Typography variant="caption" color="text.secondary">{Math.round(h.score * 100)}%</Typography>
                </Stack>
              ))}
            </Stack>
          )}
        </Section>
        <Section title="Add a policy document" subtitle="PDF, TXT or MD. Chunked, embedded and indexed on upload.">
          {user ? (
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
              <TextField select size="small" label="Default severity" value={severity} onChange={(e) => setSeverity(e.target.value)} sx={{ minWidth: 170 }}>
                {["Low", "Medium", "High", "Critical"].map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
              </TextField>
              <input ref={fileRef} type="file" hidden accept=".pdf,.txt,.md" onChange={(e) => upload(e.target.files[0])} />
              <Button variant="contained" onClick={() => fileRef.current.click()}>Upload policy</Button>
            </Stack>
          ) : <Alert severity="info">Sign in as a reviewer to upload policies.</Alert>}
          {msg && <Alert severity={msg.type} sx={{ mt: 2 }} onClose={() => setMsg(null)}>{msg.text}</Alert>}
        </Section>
      </Box>

      {docs.map((d) => (
        <Section key={d.id} title={d.name} subtitle={`${d.chunks.length} policies · ${d.source === "builtin" ? "built-in" : "uploaded"}`} sx={{ mb: 2 }}
          action={d.source === "upload" && user && <IconButton onClick={() => api.delete(`/policies/${d.id}`).then(load)}><DeleteOutlineIcon /></IconButton>}>
          {d.chunks.map((c) => (
            <Accordion key={c.code} disableGutters elevation={0} sx={{ border: 0, "&:before": { display: "none" } }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Stack direction="row" spacing={1.5} alignItems="center" sx={{ flex: 1, pr: 1 }}>
                  <Chip size="small" label={c.code} sx={{ minWidth: 92 }} />
                  <Typography fontWeight={600} sx={{ flex: 1 }}>{c.title}</Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: { xs: "none", md: "block" } }}>{c.category}</Typography>
                  <SeverityChip severity={c.severity} />
                </Stack>
              </AccordionSummary>
              <AccordionDetails><Typography variant="body2" color="text.secondary">{c.text}</Typography></AccordionDetails>
            </Accordion>
          ))}
        </Section>
      ))}
    </>
  );
}
