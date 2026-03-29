import { useState, useCallback, useRef } from "react";
import { Outlet, Link } from "react-router-dom";
import { JobProvider } from "../context/JobContext";
import { Sidebar } from "./Sidebar";

const MIN_WIDTH = 200;
const MAX_WIDTH = 500;
const INITIAL_WIDTH = 280;

export function AppShell() {
  const [sidebarWidth, setSidebarWidth] = useState(INITIAL_WIDTH);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const dragging = useRef(false);

  const handleDragStart = useCallback((e: React.PointerEvent) => {
    e.preventDefault();
    dragging.current = true;
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
  }, []);

  const handleDrag = useCallback((e: React.PointerEvent) => {
    if (!dragging.current) return;
    const newWidth = Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, e.clientX));
    setSidebarWidth(newWidth);
  }, []);

  const handleDragEnd = useCallback(() => {
    dragging.current = false;
  }, []);

  return (
    <JobProvider>
      <div className="h-screen flex flex-col overflow-hidden bg-slate-50">
        {/* Navbar */}
        <nav className="h-11 shrink-0 flex items-center justify-between px-4 bg-white border-b border-slate-200 z-40">
          <Link to="/" className="flex items-center gap-2 group">
            <div className="w-6 h-6 rounded-md bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-[10px] font-bold shadow-sm">
              H2
            </div>
            <span className="font-semibold text-slate-900 text-sm tracking-tight">
              H2Loop
            </span>
          </Link>

          {/* Mobile sidebar toggle */}
          <button
            onClick={() => setSidebarOpen((v) => !v)}
            className="md:hidden w-8 h-8 flex items-center justify-center rounded text-slate-500 hover:bg-slate-100"
            title="Toggle sidebar"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
            </svg>
          </button>
        </nav>

        {/* Body */}
        <div className="flex-1 flex overflow-hidden">
          {/* Sidebar */}
          <div
            className={`shrink-0 bg-white border-r border-slate-200 overflow-y-auto ${
              sidebarOpen ? "block" : "hidden md:block"
            }`}
            style={{ width: sidebarWidth }}
          >
            <Sidebar onNavigate={() => setSidebarOpen(false)} />
          </div>

          {/* Drag handle */}
          <div
            className="hidden md:flex w-1 shrink-0 cursor-col-resize items-center justify-center hover:bg-indigo-100 active:bg-indigo-200 transition-colors"
            onPointerDown={handleDragStart}
            onPointerMove={handleDrag}
            onPointerUp={handleDragEnd}
          />

          {/* Canvas */}
          <div className="flex-1 overflow-hidden">
            <Outlet />
          </div>
        </div>
      </div>
    </JobProvider>
  );
}
