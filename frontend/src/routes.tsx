import { Route, Routes } from "react-router-dom";

import { AppLayout } from "./components/AppLayout";
import { HomePage } from "./pages/HomePage";
import { ValidationPage } from "./pages/ValidationPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/validation" element={<ValidationPage />} />
      </Route>
    </Routes>
  );
}
