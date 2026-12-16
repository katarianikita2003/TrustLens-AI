import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { AppBar, Box, Button, Chip, Container, IconButton, Menu, MenuItem, Stack, Toolbar, Tooltip, Typography } from "@mui/material";
import ShieldOutlinedIcon from "@mui/icons-material/ShieldOutlined";
import MenuIcon from "@mui/icons-material/Menu";
import api from "../lib/api";
import { useAuth } from "../lib/auth";

const NAV = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/investigate", label: "New investigation" },
  { to: "/queue", label: "Review queue" },
  { to: "/batch", label: "Bulk screening" },
  { to: "/policies", label: "Policies" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [cfg, setCfg] = useState(null);
  const [pending, setPending] = useState(0);
  const [anchor, setAnchor] = useState(null);

  useEffect(() => {
    api.get("/config").then((r) => setCfg(r.data)).catch(() => {});
    const load = () => api.get("/stats", { params: { days: 1 } }).then((r) => setPending(r.data.pending_review)).catch(() => {});
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, []);

  const linkSx = {
    color: "rgba(255,255,255,.72)", px: 1.5, py: 0.75, borderRadius: 2, fontWeight: 600, fontSize: 14, textDecoration: "none",
    "&.active": { color: "#fff", bgcolor: "rgba(255,255,255,.14)" }, "&:hover": { color: "#fff" },
  };

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <AppBar position="sticky" sx={{ bgcolor: "#141743" }}>
        <Toolbar sx={{ gap: 2 }}>
          <Stack direction="row" alignItems="center" spacing={1} sx={{ cursor: "pointer", mr: 2 }} onClick={() => navigate("/")}>
            <ShieldOutlinedIcon sx={{ color: "#8f93ff" }} />
            <Typography variant="h6" noWrap sx={{ fontWeight: 800, letterSpacing: -0.3 }}>TrustLens<Box component="span" sx={{ color: "#8f93ff" }}> AI</Box></Typography>
          </Stack>

          <Stack direction="row" spacing={0.5} sx={{ display: { xs: "none", md: "flex" }, flex: 1 }}>
            {NAV.map((n) => (
              <Box key={n.to} component={NavLink} to={n.to} end={n.end} sx={linkSx}>
                {n.label}
                {n.to === "/queue" && pending > 0 && (
                  <Box component="span" sx={{ ml: 0.75, px: 0.8, py: 0.1, borderRadius: 5, bgcolor: "#f5b82e", color: "#141743", fontSize: 12 }}>{pending}</Box>
                )}
              </Box>
            ))}
          </Stack>
          <Box sx={{ flex: 1, display: { md: "none" } }} />

          {cfg && (
            <Tooltip title={cfg.llm_enabled ? "Decisions use Gemini with rules-engine guardrails" : "No API key set: deterministic rules engine + BM25 retrieval"}>
              <Chip size="small" label={cfg.llm_enabled ? `LLM: ${cfg.model}` : "Offline engine"}
                sx={{ color: "#fff", bgcolor: cfg.llm_enabled ? "rgba(46,125,107,.6)" : "rgba(255,255,255,.12)", display: { xs: "none", sm: "flex" } }} />
            </Tooltip>
          )}
          {user ? (
            <Button color="inherit" onClick={logout} sx={{ color: "rgba(255,255,255,.85)", whiteSpace: "nowrap" }}>Sign out<Box component="span" sx={{ display: { xs: "none", sm: "inline" }, ml: 0.5 }}>{user.name.split(" ")[0]}</Box></Button>
          ) : (
            <Button variant="contained" size="small" onClick={() => navigate("/login")} sx={{ bgcolor: "#5b5fef", whiteSpace: "nowrap" }}>Sign in</Button>
          )}
          <IconButton color="inherit" sx={{ display: { md: "none" } }} onClick={(e) => setAnchor(e.currentTarget)}><MenuIcon /></IconButton>
          <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
            {NAV.map((n) => <MenuItem key={n.to} onClick={() => { setAnchor(null); navigate(n.to); }}>{n.label}</MenuItem>)}
          </Menu>
        </Toolbar>
      </AppBar>

      <Container maxWidth="xl" sx={{ py: { xs: 3, md: 4 }, flex: 1 }}>
        <Outlet />
      </Container>

      <Box component="footer" sx={{ py: 3, textAlign: "center", color: "text.secondary", fontSize: 13 }}>
        TrustLens AI · multi-agent listing compliance · FastAPI · LangGraph · React
      </Box>
    </Box>
  );
}
