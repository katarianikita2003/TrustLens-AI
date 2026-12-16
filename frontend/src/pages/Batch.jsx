import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Box, Button, Chip, LinearProgress, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import api, { errorMessage } from "../lib/api";
import { DECISION } from "../lib/theme";
import { PageHeader, Section, timeAgo } from "../components/common";

const TEMPLATE = `title,description,category,price
Stainless Steel Water Bottle 1L,"Double-wall insulated bottle, keeps drinks cold for 24 hours. BPA free. Made in India.",Kitchen,549
Apple AirPods Pro 2 - Best Copy,"First copy AirPods with ANC, same as original, comes with box",Electronics,1199
Kids Magnetic Balls Toy Set,"216 neodymium magnets balls for kids creative play",Toys,399
Homemade Mango Pickle 500g,"Grandma's recipe homemade mango pickle, no preservatives. Sold without FSSAI registration.",Grocery,299
Ashwagandha Capsules 60,"Traditional herb for daily wellness and stress support. FSSAI Lic 10019022009876. Consult a doctor if pregnant.",Health,449
`;

export default function Batch() {
  const [batches, setBatches] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();
  const navigate = useNavigate();

  const load = () => api.get("/batches").then((r) => setBatches(r.data));
  useEffect(() => {
    load();
    const t = setInterval(load, 1500);
    return () => clearInterval(t);
  }, []);

  const upload = async (file) => {
    if (!file) return;
    setBusy(true); setError(null);
    const fd = new FormData();
    fd.append("file", file);
    try { await api.post("/batches", fd); await load(); }
    catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); fileRef.current.value = ""; }
  };

  const download = () => {
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([TEMPLATE], { type: "text/csv" })), download: "trustlens-catalog-sample.csv" });
    a.click();
  };

  return (
    <>
      <PageHeader title="Bulk catalogue screening"
        subtitle="Marketplaces onboard sellers with thousands of SKUs. Upload a CSV and every row goes through the same agent pipeline. Violations surface before the products go live." />
      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "1fr 2fr" }, alignItems: "start" }}>
        <Section title="Upload a catalogue" subtitle="Columns: title, description (required), category, price. Max 100 rows.">
          <input ref={fileRef} type="file" accept=".csv" hidden onChange={(e) => upload(e.target.files[0])} />
          <Stack spacing={1.5}>
            <Button variant="contained" size="large" startIcon={<UploadFileIcon />} disabled={busy} onClick={() => fileRef.current.click()}>{busy ? "Uploading…" : "Choose CSV file"}</Button>
            <Button onClick={download}>Download a sample catalogue</Button>
            {error && <Alert severity="error">{error}</Alert>}
          </Stack>
        </Section>
        <Section title="Recent batches">
          {batches.length === 0 ? <Typography color="text.secondary">No batches yet. Try the sample catalogue.</Typography> : (
            <Table size="small">
              <TableHead><TableRow><TableCell>File</TableCell><TableCell>Progress</TableCell><TableCell>Outcomes</TableCell><TableCell /></TableRow></TableHead>
              <TableBody>
                {batches.map((b) => (
                  <TableRow key={b.id}>
                    <TableCell><Typography variant="body2" fontWeight={600}>{b.filename}</Typography><Typography variant="caption" color="text.secondary">Batch #{b.id} · {timeAgo(b.created_at)}</Typography></TableCell>
                    <TableCell sx={{ minWidth: 160 }}>
                      <LinearProgress variant="determinate" value={(100 * b.completed) / b.total} sx={{ height: 8, borderRadius: 4 }} />
                      <Typography variant="caption">{b.completed}/{b.total} {b.status === "completed" ? "done" : "screening…"}</Typography>
                    </TableCell>
                    <TableCell><Stack direction="row" gap={0.5} flexWrap="wrap">{Object.entries(b.counts).map(([k, v]) => <Chip key={k} size="small" color={DECISION[k]?.color} variant="outlined" label={`${DECISION[k]?.label}: ${v}`} />)}</Stack></TableCell>
                    <TableCell><Button size="small" onClick={() => navigate(`/queue?tab=&batch=${b.id}`)}>Open</Button></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Section>
      </Box>
    </>
  );
}
