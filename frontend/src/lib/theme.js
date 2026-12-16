import { createTheme } from "@mui/material/styles";

export const DECISION = {
  auto_approved: { label: "Auto-approved", color: "success" },
  approved: { label: "Approved by reviewer", color: "success" },
  auto_rejected: { label: "Auto-rejected", color: "error" },
  rejected: { label: "Rejected by reviewer", color: "error" },
  pending_review: { label: "Needs review", color: "warning" },
};

export const SEVERITY_COLOR = { Low: "#2e7d6b", Medium: "#d9a21b", High: "#e0662f", Critical: "#c62839" };

const theme = createTheme({
  palette: {
    mode: "light",
    primary: { main: "#3b3fd8", dark: "#2a2da8", light: "#e9e9ff" },
    secondary: { main: "#0f766e" },
    success: { main: "#2e7d6b" },
    warning: { main: "#c98a0b" },
    error: { main: "#c62839" },
    background: { default: "#f5f6fa", paper: "#ffffff" },
    text: { primary: "#151834", secondary: "#5b6078" },
    divider: "#e5e7f0",
  },
  shape: { borderRadius: 12 },
  typography: {
    fontFamily: "'Inter Variable', Inter, system-ui, -apple-system, Segoe UI, sans-serif",
    h4: { fontWeight: 800, letterSpacing: -0.5 },
    h5: { fontWeight: 700, letterSpacing: -0.3 },
    h6: { fontWeight: 700 },
    subtitle2: { fontWeight: 600 },
    button: { textTransform: "none", fontWeight: 600 },
  },
  components: {
    MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { border: "1px solid #e5e7f0" } } },
    MuiAppBar: { styleOverrides: { root: { border: 0 } } },
    MuiChip: { styleOverrides: { root: { fontWeight: 600 } } },
    MuiTableCell: { styleOverrides: { head: { fontWeight: 700, color: "#5b6078", fontSize: 12, textTransform: "uppercase", letterSpacing: 0.4 } } },
  },
});

export default theme;
