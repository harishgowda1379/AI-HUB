import { Outlet } from "react-router-dom";
import { Link } from "react-router-dom";

export function AppLayout() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">AI Hub Agent</p>
          <h1>Foundation Shell</h1>
        </div>
        <nav className="app-nav" aria-label="Primary">
          <Link to="/">Home</Link>
          <Link to="/validation">Validation</Link>
        </nav>
      </header>
      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
