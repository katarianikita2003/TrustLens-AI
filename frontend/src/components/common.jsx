import { Box, Chip, Paper, Stack, Typography } from "@mui/material";
import { DECISION, SEVERITY_COLOR } from "../lib/theme";

export function DecisionChip({ decision, status, size = "small" }) {
  if (status && status !== "completed" && status !== "failed")
    return <Chip size={size} label={status === "queued" ? "Queued" : "Investigating…"} color="primary" variant="outlined" />;
  if (status === "failed") return <Chip size={size} label="Pipeline failed" color="error" variant="outlined" />;
  const d = DECISION[decision];
  return d ? <Chip size={size} label={d.label} color={d.color} variant={decision.startsWith("auto") ? "outlined" : "filled"} /> : null;
}

export function SeverityChip({ severity, size = "small" }) {
  if (!severity) return null;
  const c = SEVERITY_COLOR[severity];
  return <Chip size={size} label={severity} sx={{ bgcolor: `${c}1a`, color: c, border: `1px solid ${c}55` }} />;
}

export function RiskBar({ score }) {
  if (score == null) return <Typography color="text.secondary">–</Typography>;
  const color = score >= 80 ? SEVERITY_COLOR.Critical : score >= 60 ? SEVERITY_COLOR.High : score >= 30 ? SEVERITY_COLOR.Medium : SEVERITY_COLOR.Low;
  return (
    <Stack direction="row" alignItems="center" spacing={1} sx={{ minWidth: 110 }}>
      <Box sx={{ flex: 1, height: 6, bgcolor: "#eceef5", borderRadius: 3, overflow: "hidden" }}>
        <Box sx={{ width: `${score}%`, height: "100%", bgcolor: color }} />
      </Box>
      <Typography variant="body2" fontWeight={700} sx={{ width: 26, textAlign: "right" }}>{score}</Typography>
    </Stack>
  );
}

export function Section({ title, subtitle, action, children, sx }) {
  return (
    <Paper sx={{ p: { xs: 2, md: 3 }, ...sx }}>
      {(title || action) && (
        <Stack direction="row" alignItems="flex-start" justifyContent="space-between" sx={{ mb: 2 }} spacing={2}>
          <Box>
            {title && <Typography variant="h6">{title}</Typography>}
            {subtitle && <Typography variant="body2" color="text.secondary">{subtitle}</Typography>}
          </Box>
          {action}
        </Stack>
      )}
      {children}
    </Paper>
  );
}

export function Stat({ label, value, hint, color }) {
  return (
    <Paper sx={{ p: 2.5, height: "100%" }}>
      <Typography variant="body2" color="text.secondary" fontWeight={600}>{label}</Typography>
      <Typography variant="h4" sx={{ mt: 0.5, color }}>{value ?? "–"}</Typography>
      {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
    </Paper>
  );
}

export function PageHeader({ title, subtitle, action }) {
  return (
    <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "flex-end" }} spacing={2} sx={{ mb: 3 }}>
      <Box>
        <Typography variant="h4">{title}</Typography>
        {subtitle && <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 760 }}>{subtitle}</Typography>}
      </Box>
      {action}
    </Stack>
  );
}

export const timeAgo = (iso) => {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
};
