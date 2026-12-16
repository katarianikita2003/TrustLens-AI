import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Box, Button, Chip, IconButton, InputAdornment, Stack, TextField, Typography } from "@mui/material";
import CloudUploadOutlinedIcon from "@mui/icons-material/CloudUploadOutlined";
import CloseIcon from "@mui/icons-material/Close";
import api, { errorMessage } from "../lib/api";
import { PageHeader, Section } from "../components/common";

const EMPTY = { title: "", category: "", price: "", description: "" };

export default function NewInvestigation() {
  const [form, setForm] = useState(EMPTY);
  const [image, setImage] = useState(null);
  const [preview, setPreview] = useState(null);
  const [samples, setSamples] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [drag, setDrag] = useState(false);
  const fileRef = useRef();
  const navigate = useNavigate();

  useEffect(() => { api.get("/samples").then((r) => setSamples(r.data)).catch(() => {}); }, []);
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  const pickFile = (f) => {
    if (!f) return;
    if (!f.type.startsWith("image/")) return setError("Please choose an image file (JPG, PNG, WEBP).");
    if (f.size > 5 * 1024 * 1024) return setError("Image must be 5 MB or smaller.");
    setError(null);
    setImage(f);
    setPreview(URL.createObjectURL(f));
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const fd = new FormData();
    Object.entries(form).forEach(([k, v]) => v !== "" && fd.append(k, v));
    if (image) fd.append("image", image);
    try {
      const { data } = await api.post("/investigations", fd);
      navigate(`/investigations/${data.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <PageHeader title="Investigate a product listing"
        subtitle="Paste a listing the way a seller would submit it. You will see each agent work in real time, then get a decision with cited policies and evidence." />
      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "2fr 1fr" } }}>
        <Section>
          <Box component="form" onSubmit={submit}>
            <Stack spacing={2.5}>
              <TextField label="Product title" required value={form.title} onChange={set("title")} inputProps={{ maxLength: 300, minLength: 3 }} fullWidth />
              <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
                <TextField label="Category" value={form.category} onChange={set("category")} fullWidth placeholder="e.g. Health & Wellness" />
                <TextField label="Price" type="number" value={form.price} onChange={set("price")} fullWidth
                  InputProps={{ startAdornment: <InputAdornment position="start">₹</InputAdornment> }} inputProps={{ min: 0 }}
                  helperText="Used to spot luxury brands sold suspiciously cheap" />
              </Stack>
              <TextField label="Description" required multiline minRows={6} value={form.description} onChange={set("description")}
                inputProps={{ maxLength: 5000, minLength: 10 }} helperText={`${form.description.length}/5000`} fullWidth />

              <Box onClick={() => fileRef.current.click()}
                onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
                onDrop={(e) => { e.preventDefault(); setDrag(false); pickFile(e.dataTransfer.files[0]); }}
                sx={{ border: "2px dashed", borderColor: drag ? "primary.main" : "divider", borderRadius: 3, p: 3, textAlign: "center", cursor: "pointer", bgcolor: drag ? "primary.light" : "#fafbfe" }}>
                <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => pickFile(e.target.files[0])} />
                {preview ? (
                  <Stack direction="row" spacing={2} alignItems="center" justifyContent="center">
                    <Box component="img" src={preview} alt="preview" sx={{ height: 96, borderRadius: 2 }} />
                    <Box textAlign="left"><Typography fontWeight={600}>{image.name}</Typography><Typography variant="body2" color="text.secondary">{(image.size / 1024).toFixed(0)} KB · EXIF is stripped on upload</Typography></Box>
                    <IconButton onClick={(e) => { e.stopPropagation(); setImage(null); setPreview(null); }}><CloseIcon /></IconButton>
                  </Stack>
                ) : (
                  <>
                    <CloudUploadOutlinedIcon color="primary" sx={{ fontSize: 36 }} />
                    <Typography fontWeight={600}>Drop a product image or click to browse</Typography>
                    <Typography variant="body2" color="text.secondary">Optional · JPG/PNG/WEBP up to 5 MB · checked by the Vision agent and for reuse across listings</Typography>
                  </>
                )}
              </Box>

              {error && <Alert severity="error">{error}</Alert>}
              <Stack direction="row" spacing={1}>
                <Button type="submit" variant="contained" size="large" disabled={busy}>{busy ? "Submitting…" : "Run investigation"}</Button>
                <Button size="large" onClick={() => { setForm(EMPTY); setImage(null); setPreview(null); }}>Clear</Button>
              </Stack>
            </Stack>
          </Box>
        </Section>

        <Stack spacing={2}>
          <Section title="Try an example" subtitle="Real-world patterns sellers use, from clean to clearly prohibited">
            <Stack direction="row" flexWrap="wrap" gap={1}>
              {samples.map((s) => (
                <Chip key={s.title} label={s.title.length > 38 ? `${s.title.slice(0, 38)}…` : s.title} variant="outlined" clickable
                  onClick={() => setForm({ title: s.title, category: s.category, price: String(s.price), description: s.description })} />
              ))}
            </Stack>
          </Section>
          <Section title="What happens next">
            <Stack spacing={1.25}>
              {[
                ["Rules, Retrieval and Vision agents", "run in parallel: regex red flags + price anomalies, hybrid BM25/embedding search over policies, image analysis and duplicate-photo check"],
                ["Compliance agent", "decides with cited policy codes and exact evidence quotes; guardrails drop anything not grounded"],
                ["Risk & Routing agent", "scores 0–100 and routes: auto-approve, auto-reject, or a human reviewer"],
                ["Report agent", "writes a summary and tells the seller how to fix the listing"],
              ].map(([t, d], i) => (
                <Stack key={t} direction="row" spacing={1.5}>
                  <Box sx={{ width: 24, height: 24, borderRadius: "50%", bgcolor: "primary.light", color: "primary.main", fontWeight: 700, fontSize: 13, display: "grid", placeItems: "center", flexShrink: 0 }}>{i + 1}</Box>
                  <Typography variant="body2"><b>{t}</b> {d}</Typography>
                </Stack>
              ))}
            </Stack>
          </Section>
        </Stack>
      </Box>
    </>
  );
}
