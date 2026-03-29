import { BrowserRouter, Routes, Route, Link, useLocation } from "react-router-dom";
import { CreateJob } from "./pages/CreateJob";
import { JobList } from "./pages/JobList";
import { JobDetail } from "./pages/JobDetail";

function NavLink({ to, children }: { to: string; children: React.ReactNode }) {
  const { pathname } = useLocation();
  const active = pathname === to || (to === "/jobs" && pathname.startsWith("/jobs"));
  return (
    <Link
      to={to}
      className={`text-sm font-medium px-3 py-1.5 rounded-md transition-colors ${
        active
          ? "bg-indigo-50 text-indigo-700"
          : "text-slate-500 hover:text-slate-900 hover:bg-slate-100"
      }`}
    >
      {children}
    </Link>
  );
}

function Layout() {
  return (
    <div className="min-h-screen bg-slate-50">
      <nav className="sticky top-0 z-40 bg-white/80 backdrop-blur-md border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex items-center justify-between h-14">
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-sm font-bold shadow-sm">
              H2
            </div>
            <span className="font-semibold text-slate-900 text-base tracking-tight">
              H2Loop
            </span>
          </Link>
          <div className="flex items-center gap-1">
            <NavLink to="/">Analyze</NavLink>
            <NavLink to="/jobs">Jobs</NavLink>
          </div>
        </div>
      </nav>
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
        <Routes>
          <Route path="/" element={<CreateJob />} />
          <Route path="/jobs" element={<JobList />} />
          <Route path="/jobs/:id" element={<JobDetail />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Layout />
    </BrowserRouter>
  );
}
