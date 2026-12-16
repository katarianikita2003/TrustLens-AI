import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Alert, Box, Button, Paper, Stack, TextField, Typography } from "@mui/material";
import { useAuth } from "../lib/auth";
import { errorMessage } from "../lib/api";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError(null);
    try { await login(email, password); navigate(location.state?.from || "/queue"); }
    catch (err) { setError(errorMessage(err)); setBusy(false); }
  };

  return (
    <Box sx={{ display: "grid", placeItems: "center", py: 6 }}>
      <Paper sx={{ p: 4, width: "100%", maxWidth: 420 }}>
        <Typography variant="h5">Reviewer sign in</Typography>
        <Typography color="text.secondary" sx={{ mb: 3 }}>Reviewers can approve or reject flagged listings, upload policies and re-run investigations.</Typography>
        <Stack component="form" spacing={2} onSubmit={submit}>
          <TextField label="Email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <TextField label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          {error && <Alert severity="error">{error}</Alert>}
          <Button type="submit" variant="contained" size="large" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
          <Typography variant="caption" color="text.secondary">The demo reviewer account is set with ADMIN_EMAIL / ADMIN_PASSWORD on the server (see README).</Typography>
        </Stack>
      </Paper>
    </Box>
  );
}
