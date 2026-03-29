import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { CanvasView } from "./components/CanvasView";
import { EmptyCanvas } from "./components/EmptyCanvas";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<EmptyCanvas />} />
          <Route path="/jobs/:id" element={<CanvasView />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
