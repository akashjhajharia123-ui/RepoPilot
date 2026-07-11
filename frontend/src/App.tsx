import { NavLink, Route, Routes } from "react-router-dom";
import { Dashboard } from "./pages/Dashboard";
import { EvalDashboard } from "./pages/EvalDashboard";
import { IssueSubmission } from "./pages/IssueSubmission";
import { RepositoryExplorer } from "./pages/RepositoryExplorer";
import { RepositoryIngest } from "./pages/RepositoryIngest";
import { RunView } from "./pages/RunView";

export function App() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <h1>🛠 RepoPilot</h1>
        <nav>
          <NavLink to="/" end>
            Dashboard
          </NavLink>
          <NavLink to="/repositories/new">Ingest repository</NavLink>
          <NavLink to="/issues/new">Submit issue</NavLink>
          <NavLink to="/evals">Evaluation</NavLink>
        </nav>
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/repositories/new" element={<RepositoryIngest />} />
          <Route path="/repositories/:repositoryId" element={<RepositoryExplorer />} />
          <Route path="/issues/new" element={<IssueSubmission />} />
          <Route path="/runs/:runId" element={<RunView />} />
          <Route path="/evals" element={<EvalDashboard />} />
        </Routes>
      </main>
    </div>
  );
}
