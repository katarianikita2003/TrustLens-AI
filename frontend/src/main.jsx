import "@fontsource-variable/inter";
import React, { lazy, Suspense } from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { CssBaseline, LinearProgress, ThemeProvider } from "@mui/material";
import theme from "./lib/theme";
import { AuthProvider } from "./lib/auth";
import Layout from "./components/Layout";

// Route-level code splitting keeps the first paint small.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const NewInvestigation = lazy(() => import("./pages/NewInvestigation"));
const Investigation = lazy(() => import("./pages/Investigation"));
const Queue = lazy(() => import("./pages/Queue"));
const Batch = lazy(() => import("./pages/Batch"));
const Policies = lazy(() => import("./pages/Policies"));
const Login = lazy(() => import("./pages/Login"));

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<LinearProgress />}>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Dashboard />} />
                <Route path="investigate" element={<NewInvestigation />} />
                <Route path="investigations/:id" element={<Investigation />} />
                <Route path="queue" element={<Queue />} />
                <Route path="batch" element={<Batch />} />
                <Route path="policies" element={<Policies />} />
                <Route path="login" element={<Login />} />
                <Route path="*" element={<Dashboard />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  </React.StrictMode>
);
