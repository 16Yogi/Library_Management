import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import api from "../api/client";

const links = [
  { to: "/", label: "Dashboard", end: true, icon: "grid", title: "Library Dashboard", subtitle: "Welcome back, Admin" },
  { to: "/books", label: "Catalog", icon: "book", title: "Catalog", subtitle: "Search and add books and copies" },
  { to: "/issues", label: "Loans & Issues", icon: "loan", title: "Loans & Issues", subtitle: "Issue, renew, and return copies" },
  { to: "/reservations", label: "Reservations", icon: "clock", title: "Reservations", subtitle: "Review the hold queue" },
  { to: "/fines", label: "Fines & Fees", icon: "coin", title: "Fines & Fees", subtitle: "Balances and recorded payments" },
  { to: "/users", label: "Members", icon: "users", admin: true, title: "Members Management", subtitle: "Manage student, staff, and admin library accounts" },
  { to: "/settings", label: "Settings", icon: "gear", title: "Settings", subtitle: "Signed-in circulation account" },
];

export default function Shell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const page = links.find((link) => (link.end ? pathname === "/" : pathname.startsWith(link.to))) || links[0];
  const [query, setQuery] = useState("");
  const [alerts, setAlerts] = useState(0);

  useEffect(() => {
    api.get("/reports/dashboard")
      .then((res) => setAlerts(Number(res.data.overdue || 0) + Number(res.data.pending_requests || 0)))
      .catch(() => setAlerts(0));
  }, []);

  const initials = (user.full_name || "A").split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase();

  return (
    <div className="min-h-screen grid grid-cols-[240px_1fr]">
      <aside className="flex min-h-screen flex-col border-r border-slate-800 bg-slate-900 text-white" style={{ backgroundColor: "#0f172a" }}>
        <div className="px-5 py-5 border-b border-slate-800">
          <p className="text-[11px] tracking-[0.22em] text-slate-400">LIBRARY</p>
          <h1 className="text-lg font-semibold mt-1 text-white">Circulation Admin</h1>
        </div>
        <nav className="flex flex-1 flex-col gap-1 p-3">
          {links.filter((link) => !link.admin || user.role === "admin").map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm whitespace-nowrap ${
                  isActive
                    ? "bg-blue-600 text-white font-semibold shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <Icon name={link.icon} />
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="m-3 flex items-center gap-3 rounded-xl bg-slate-800 p-3">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-blue-600 text-xs font-semibold">{initials}</span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium truncate">{user.full_name}</p>
            <p className="text-xs text-slate-400 truncate">{user.email}</p>
          </div>
          <button
            className="text-xs text-slate-300 hover:text-white"
            onClick={async () => { await logout(); navigate("/login"); }}
          >
            Logout
          </button>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-10 flex flex-wrap items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 shadow-sm md:px-6">
          <div className="mr-auto flex min-w-[200px] items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-blue-50 text-blue-600">
              <Icon name={page.icon} />
            </span>
            <div>
              <p className="text-base font-semibold leading-tight text-slate-900">{page.title}</p>
              <p className="text-xs text-slate-500">{page.subtitle}</p>
            </div>
          </div>
          <form
            className="order-3 w-full md:order-none md:w-80"
            onSubmit={(event) => {
              event.preventDefault();
              navigate(`/books?q=${encodeURIComponent(query)}`);
            }}
          >
            <input
              className="w-full rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:bg-white focus:ring-2 focus:ring-blue-600/20"
              placeholder="Search books, members, transactions..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </form>
          <button className="relative grid h-10 w-10 place-items-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50" onClick={() => navigate("/issues")} aria-label="Notifications">
            <Icon name="bell" />
            <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-red-500" />
          </button>
          <button className="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm hover:bg-blue-700" onClick={() => navigate("/issues")}>+ Issue Book / Copy</button>
          <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1 pr-3">
            <span className="grid h-8 w-8 place-items-center rounded-full bg-slate-900 text-[11px] font-semibold text-white">{initials}</span>
            <span className="text-sm font-medium text-slate-900">{user.full_name}</span>
            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium capitalize text-blue-700">{user.role}</span>
          </div>
        </header>
        <main className="p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function Icon({ name }) {
  const paths = {
    grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
    book: "M5 4h10a2 2 0 0 1 2 2v14H7a2 2 0 0 0-2 2V4zM5 4a2 2 0 0 0-2 2v14",
    loan: "M7 7h10M7 12h10M7 17h6",
    clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
    coin: "M12 3c4 0 7 1.3 7 3s-3 3-7 3-7-1.3-7-3 3-3 7-3zM5 6v4c0 1.7 3 3 7 3s7-1.3 7-3V6M5 10v4c0 1.7 3 3 7 3s7-1.3 7-3v-4",
    users: "M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM16 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM4 19c.4-2.4 2.4-4 5-4s4.6 1.6 5 4M14 15c1.8.2 3.2 1.3 3.8 3",
    gear: "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM12 3v2M12 19v2M4.9 6.5l1.7 1M17.4 16.5l1.7 1M4.9 17.5l1.7-1M17.4 7.5l1.7-1",
    bell: "M6 16h12l-1.2-2.2A6 6 0 0 1 16 9.5V9a4 4 0 1 0-8 0v.5a6 6 0 0 1-.8 4.3L6 16zM10 18a2 2 0 0 0 4 0",
  };
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      <path d={paths[name]} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
