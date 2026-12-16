import { useCallback, useEffect, useState } from "react";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Chip, CircularProgress, Divider, LinearProgress,
  Stack, TextField, Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorIcon from "@mui/icons-material/Error";
import RemoveCircleOutlineIcon from "@mui/icons-material/RemoveCircleOutline";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import GavelIcon from "@mui/icons-material/Gavel";
import PictureAsPdfOutlinedIcon from "@mui/icons-material/PictureAsPdfOutlined";
import api, { errorMessage, imageUrl } from "../lib/api";
import { useAuth } from "../lib/auth";
import { DECISION, SEVERITY_COLOR } from "../lib/theme";
import { exportInvestigationPdf } from "../lib/exportPdf";
import { DecisionChip, RiskBar, Section, SeverityChip } from "../components/common";

const AGENTS = ["Rules Agent", "Policy Retrieval Agent", "Vision Agent", "Compliance Agent", "Risk & Routing Agent", "Report Agent"];

function Timeline({ events, running }) {
  const latest = {};
  events.forEach((e) => { latest[e.agent] = e; });
  return (
    <Stack spacing={0}>
      {AGENTS.map((a, i) => {
        const e = latest[a];
        const st = e?.status;
        const icon = st === "completed" ? <CheckCircleIcon color="success" />
          : st === "failed" ? <ErrorIcon color="error" />
          : st === "skipped" ? <RemoveCircleOutlineIcon sx={{ color: "text.disabled" }} />
          : st === "running" ? <CircularProgress size={20} />
          : <Box sx={{ width: 20, height: 20, borderRadius: "50%", border: "2px solid", borderColor: "divider" }} />;
        return (
          <Stack key={a} direction="row" spacing={1.5}>
            <Stack alignItems="center" sx={{ width: 24 }}>
              <Box sx={{ height: 24, display: "grid", placeItems: "center" }}>{icon}</Box>
              {i < AGENTS.length - 1 && <Box sx={{ width: 2, flex: 1, minHeight: 18, bgcolor: st === "completed" || st === "skipped" ? "success.light" : "divider" }} />}
            </Stack>
            <Box sx={{ pb: 1.5, flex: 1 }}>
              <Stack direction="row" justifyContent="space-between">
                <Typography variant="body2" fontWeight={700}>{a}{i < 3 && <Typography component="span" variant="caption" color="text.secondary"> · parallel</Typography>}</Typography>
                {e?.duration_ms != null && <Typography variant="caption" color="text.secondary">{e.duration_ms < 1 ? "<1" : e.duration_ms} ms</Typography>}
              </Stack>
              <Typography variant="body2" color="text.secondary">{e?.detail || (running ? (st === "running" ? "Working…" : "Waiting") : "")}</Typography>
            </Box>
          </Stack>
        );
      })}
    </Stack>
  );
}

function ReviewPanel({ inv, onDone }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  if (!user)
    return (
      <Alert severity="info" action={<Button color="inherit" onClick={() => navigate("/login", { state: { from: `/investigations/${inv.id}` } })}>Sign in</Button>}>
        Reviewers can approve or reject this listing and leave an audit note.
      </Alert>
    );
  const send = async (decision) => {
    setBusy(true); setErr(null);
    try { onDone((await api.post(`/investigations/${inv.id}/review`, { decision, note })).data); setNote(""); }
    catch (e) { setErr(errorMessage(e)); }
    finally { setBusy(false); }
  };
  return (
    <Stack spacing={1.5}>
      <TextField label="Reviewer note (kept in the audit log)" multiline minRows={2} value={note} onChange={(e) => setNote(e.target.value)} />
      {err && <Alert severity="error">{err}</Alert>}
      <Stack direction="row" spacing={1}>
        <Button variant="contained" color="success" disabled={busy} onClick={() => send("approved")}>Approve listing</Button>
        <Button variant="contained" color="error" disabled={busy} onClick={() => send("rejected")}>Reject listing</Button>
      </Stack>
    </Stack>
  );
}

export default function Investigation() {
  const { id } = useParams();
  const [inv, setInv] = useState(null);
  const [notFound, setNotFound] = useState(false);
  const { user } = useAuth();

  const load = useCallback(() => api.get(`/investigations/${id}`).then((r) => { setInv(r.data); return r.data; }), [id]);

  useEffect(() => {
    let timer, alive = true;
    const tick = () => load().then((d) => { if (alive && !["completed", "failed"].includes(d.status)) timer = setTimeout(tick, 600); })
      .catch((e) => e.response?.status === 404 && setNotFound(true));
    tick();
    return () => { alive = false; clearTimeout(timer); };
  }, [load]);

  if (notFound) return <Alert severity="warning">Investigation #{id} does not exist. <RouterLink to="/queue">Back to the queue</RouterLink></Alert>;
  if (!inv) return <LinearProgress />;

  const running = !["completed", "failed"].includes(inv.status);
  const r = inv.report || {};
  const risk = r.risk || {};
  const d = DECISION[inv.decision];
  const bannerColor = d?.color === "error" ? SEVERITY_COLOR.Critical : d?.color === "success" ? SEVERITY_COLOR.Low : "#c98a0b";

  return (
    <>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 2 }}>
        <Button startIcon={<ArrowBackIcon />} component={RouterLink} to="/queue">Review queue</Button>
        {!running && inv.report && <Button startIcon={<PictureAsPdfOutlinedIcon />} onClick={() => exportInvestigationPdf(inv)}>Export PDF</Button>}
      </Stack>

      <Stack direction={{ xs: "column", md: "row" }} justifyContent="space-between" spacing={1} sx={{ mb: 3 }}>
        <Box>
          <Typography variant="overline" color="text.secondary">Case #{inv.id}{inv.category ? ` · ${inv.category}` : ""}{inv.price ? ` · ₹${inv.price.toLocaleString("en-IN")}` : ""}</Typography>
          <Typography variant="h4">{inv.title}</Typography>
        </Box>
        <Stack direction="row" spacing={1} alignItems="center"><DecisionChip decision={inv.decision} status={inv.status} size="medium" /><SeverityChip severity={inv.severity} size="medium" /></Stack>
      </Stack>

      {running && <LinearProgress sx={{ mb: 2 }} />}
      {inv.status === "failed" && <Alert severity="error" sx={{ mb: 2 }}>The pipeline failed and the case was sent to manual review. {inv.error}</Alert>}

      {!running && inv.report && (
        <Box sx={{ p: 3, mb: 2, borderRadius: 3, color: "#fff", background: `linear-gradient(120deg, ${bannerColor}, ${bannerColor}cc)` }}>
          <Stack direction={{ xs: "column", md: "row" }} spacing={3} justifyContent="space-between">
            <Box sx={{ maxWidth: 760 }}>
              <Typography variant="overline" sx={{ opacity: 0.85 }}>{r.violation ? "Policy violation detected" : "No violation found"}</Typography>
              <Typography variant="h5" sx={{ mb: 1 }}>{d?.label}</Typography>
              <Typography sx={{ opacity: 0.95 }}>{r.summary}</Typography>
              <Typography variant="body2" sx={{ opacity: 0.85, mt: 1 }}><GavelIcon sx={{ fontSize: 16, verticalAlign: "-3px", mr: 0.5 }} />{risk.routing_reason}</Typography>
            </Box>
            <Stack direction="row" spacing={3} sx={{ flexShrink: 0 }}>
              {[["Risk score", inv.risk_score], ["Confidence", `${inv.confidence}%`], ["Time", inv.duration_ms < 1000 ? `${inv.duration_ms} ms` : `${(inv.duration_ms / 1000).toFixed(1)}s`]].map(([k, v]) => (
                <Box key={k} textAlign="center"><Typography variant="h4">{v}</Typography><Typography variant="caption" sx={{ opacity: 0.85 }}>{k}</Typography></Box>
              ))}
            </Stack>
          </Stack>
        </Box>
      )}

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "1fr 2fr" }, alignItems: "start" }}>
        <Stack spacing={2}>
          <Section title="Agent execution" subtitle={running ? "Live: updating as each agent finishes" : `Engine: ${inv.engine}`}>
            <Timeline events={inv.events} running={running} />
          </Section>

          {!running && inv.report && (
            <Section title="Human review" subtitle={inv.decision === "pending_review" ? "This case is waiting for a reviewer" : "Override or confirm the outcome"}>
              <ReviewPanel inv={inv} onDone={setInv} />
              {inv.reviews.length > 0 && (
                <Stack spacing={1} sx={{ mt: 2 }}>
                  <Divider />
                  <Typography variant="subtitle2">Audit trail</Typography>
                  {inv.reviews.map((rv, i) => (
                    <Box key={i} sx={{ p: 1.5, bgcolor: "#f7f8fc", borderRadius: 2 }}>
                      <Typography variant="body2"><b>{rv.reviewer_name}</b> changed <i>{DECISION[rv.previous_decision]?.label || rv.previous_decision}</i> → <b>{DECISION[rv.decision]?.label}</b></Typography>
                      {rv.note && <Typography variant="body2" color="text.secondary">“{rv.note}”</Typography>}
                      <Typography variant="caption" color="text.secondary">{new Date(rv.created_at).toLocaleString()} · {rv.agrees_with_ai ? "agreed with AI" : "overrode AI"}</Typography>
                    </Box>
                  ))}
                </Stack>
              )}
            </Section>
          )}

          <Section title="Listing as submitted">
            {inv.has_image && <Box component="img" src={imageUrl(inv.id)} alt={inv.title} sx={{ width: "100%", borderRadius: 2, mb: 2, border: "1px solid", borderColor: "divider" }} />}
            <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{inv.description}</Typography>
          </Section>
        </Stack>

        {!running && inv.report ? (
          <Stack spacing={2}>
            <Section title="Violated policies" subtitle="Each citation is checked against the retrieved policies and the listing text">
              {r.violated_policies.length === 0 && <Typography color="text.secondary">None. The listing appears compliant.</Typography>}
              <Stack spacing={1.5}>
                {r.violated_policies.map((v) => (
                  <Box key={v.code} sx={{ p: 2, borderRadius: 2, border: "1px solid", borderColor: "divider", borderLeft: `4px solid ${SEVERITY_COLOR[v.severity] || "#999"}` }}>
                    <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.5 }}>
                      <Chip size="small" label={v.code} /><Typography fontWeight={700}>{v.title}</Typography><SeverityChip severity={v.severity} />
                    </Stack>
                    <Typography variant="body2">{v.reason}</Typography>
                    {v.evidence && <Typography variant="body2" sx={{ mt: 1, p: 1, bgcolor: "#fff6e0", borderRadius: 1, fontFamily: "monospace" }}>Evidence: “{v.evidence}”</Typography>}
                  </Box>
                ))}
              </Stack>
              {r.seller_guidance && (
                <Alert severity="info" sx={{ mt: 2 }}><b>How the seller can fix this:</b> {r.seller_guidance}</Alert>
              )}
              {r.guardrail_notes?.length > 0 && (
                <Alert severity="warning" sx={{ mt: 2 }}><b>Guardrails applied:</b> {r.guardrail_notes.join(" ")}</Alert>
              )}
            </Section>

            <Section title="Why this risk score?" subtitle="Transparent, additive scoring: every point is explained">
              <Stack spacing={1}>
                {risk.factors?.map((f) => (
                  <Stack key={f.factor} direction="row" alignItems="center" spacing={2}>
                    <Typography variant="body2" sx={{ flex: 1 }}>{f.factor}</Typography>
                    <Box sx={{ width: 160, height: 8, bgcolor: "#eceef5", borderRadius: 4 }}><Box sx={{ width: `${Math.min(f.points, 100)}%`, height: "100%", bgcolor: "primary.main", borderRadius: 4 }} /></Box>
                    <Typography variant="body2" fontWeight={700} sx={{ width: 36, textAlign: "right" }}>+{f.points}</Typography>
                  </Stack>
                ))}
                <Divider />
                <Stack direction="row" alignItems="center" spacing={2}><Typography variant="body2" fontWeight={700} sx={{ flex: 1 }}>Final score (capped at 100)</Typography><Box sx={{ width: 212 }}><RiskBar score={inv.risk_score} /></Box></Stack>
              </Stack>
            </Section>

            <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" } }}>
              <Section title="Rules engine signals">
                {r.signals.length === 0 ? <Typography color="text.secondary" variant="body2">No red-flag patterns matched.</Typography> : (
                  <Stack spacing={1}>
                    {r.signals.map((s, i) => (
                      <Box key={i}><Typography variant="body2" fontWeight={700}>{s.code} · {s.title}</Typography>
                        <Typography variant="body2" color="text.secondary">{s.source.includes("price") ? "Matched + price anomaly: " : "Matched: "}{s.matches.join(", ")} (weight {s.weight})</Typography></Box>
                    ))}
                  </Stack>
                )}
              </Section>
              <Section title="Vision agent">
                {r.vision?.skipped ? <Typography variant="body2" color="text.secondary">{r.vision.reason}</Typography> : (
                  <Stack spacing={0.75}>
                    <Typography variant="body2"><b>Sees:</b> {r.vision.description}</Typography>
                    <Typography variant="body2"><b>Risk:</b> {r.vision.risk} · <b>Matches title:</b> {r.vision.matches_listing ? "yes" : "no"}</Typography>
                    {r.vision.visible_text && <Typography variant="body2"><b>Text in image:</b> {r.vision.visible_text}</Typography>}
                    <Typography variant="body2" color="text.secondary">{r.vision.reason}</Typography>
                  </Stack>
                )}
                {r.vision?.duplicate_of?.length > 0 && (
                  <Alert severity="warning" sx={{ mt: 1 }}>Same photo already used on: {r.vision.duplicate_of.map((x) => <RouterLink key={x.id} to={`/investigations/${x.id}`} style={{ marginRight: 8 }}>#{x.id}</RouterLink>)}</Alert>
                )}
              </Section>
            </Box>

            <Accordion disableGutters sx={{ border: "1px solid", borderColor: "divider", borderRadius: 3, "&:before": { display: "none" } }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography fontWeight={700}>Retrieved policy context ({r.retrieved_policies.length})</Typography></AccordionSummary>
              <AccordionDetails>
                <Stack spacing={1.5}>
                  {r.retrieved_policies.map((p) => (
                    <Box key={p.code}>
                      <Stack direction="row" spacing={1} alignItems="center">
                        <Chip size="small" label={p.code} /><Typography variant="body2" fontWeight={700}>{p.title}</Typography>
                        <Typography variant="caption" color="text.secondary">
                          {p.added_by === "rules" ? "added by rules engine" : `relevance ${Math.round(p.relevance * 100)}% · keyword #${p.keyword_rank != null ? p.keyword_rank + 1 : "–"}${p.semantic_rank != null ? ` · semantic #${p.semantic_rank + 1}` : ""}`}
                        </Typography>
                      </Stack>
                      <Typography variant="body2" color="text.secondary">{p.text}</Typography>
                    </Box>
                  ))}
                </Stack>
              </AccordionDetails>
            </Accordion>
            {user && <Button sx={{ alignSelf: "flex-start" }} onClick={() => api.post(`/investigations/${inv.id}/rerun`).then(() => window.location.reload())}>Re-run pipeline</Button>}
          </Stack>
        ) : (
          <Section title="Investigating…" subtitle="Results appear here as soon as the Report agent finishes.">
            <LinearProgress />
          </Section>
        )}
      </Box>
    </>
  );
}
