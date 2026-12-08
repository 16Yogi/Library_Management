import { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [issues, setIssues] = useState([]);
  const [reservations, setReservations] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [tab, setTab] = useState("issue");
  const [filter, setFilter] = useState("");
  const issueForm = useForm();
  const bookForm = useForm();

  function load() {
    api.get("/reports/dashboard").then((res) => setData(res.data)).catch((err) => setError(err.response?.data?.message || "Could not load dashboard"));
    api.get("/issues").then((res) => setIssues(res.data.items || [])).catch(() => setIssues([]));
    api.get("/reservations").then((res) => setReservations(res.data || [])).catch(() => setReservations([]));
  }
  useEffect(() => { load(); }, []);

  const rows = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return issues.filter((row) => !needle || `${row.user_name} ${row.book_title} ${row.user_id}`.toLowerCase().includes(needle));
  }, [issues, filter]);

  const activity = useMemo(() => bucketActivity(issues), [issues]);

  if (error) return <p className="text-sm text-red-700">{error}</p>;
  if (!data) return <p className="text-sm text-slate-500">Loading dashboard…</p>;

  if (user.role !== "admin") {
    return (
      <div className="space-y-4">
        <h2 className="text-lg font-semibold">Your library</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Kpi label="Issued" value={data.issued} hint="Open loans" />
          <Kpi label="Overdue" value={data.overdue} hint="Past due date" />
          <Kpi label="Requests" value={data.pending_requests} hint="Open reservations" />
          <Kpi label="Fine balance" value={data.balance ?? "—"} hint="Amount due" />
        </div>
        <LoanTable rows={data.history || []} />
      </div>
    );
  }

  const outstanding = Math.max(0, Number(data.fines_charged || 0) - Number(data.fines_collected || 0));
  const kpis = [
    ["Active Loans", data.issued, "Currently checked out"],
    ["Books Cataloged", data.books, `${data.copies} copies on shelf records`],
    ["Active Members", data.users, `${data.students} students · ${data.teachers} teachers`],
    ["Pending Reservations", data.pending_requests, "Waiting for a copy"],
    ["Outstanding Fines", outstanding.toFixed(2), "Charged minus collected"],
  ];

  return (
    <div className="space-y-5">
      <section className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        {kpis.map(([label, value, hint]) => <Kpi key={label} label={label} value={value} hint={hint} />)}
      </section>

      <section className="grid xl:grid-cols-[minmax(0,1.9fr)_minmax(280px,1fr)] gap-4">
        <div className="card p-4">
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <h2 className="font-semibold mr-auto">Recent Transactions & Loans</h2>
            <input className="field md:w-56" placeholder="Filter member or title" value={filter} onChange={(event) => setFilter(event.target.value)} />
            <button className="btn-ghost" onClick={() => navigate("/issues")}>Filter</button>
          </div>
          <LoanTable rows={rows.slice(0, 8)} />
        </div>
        <div className="card p-4">
          <h2 className="font-semibold">Quick Action: Catalog & Issue</h2>
          <div className="mt-3 grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm">
            <button className={tab === "issue" ? "rounded-md bg-white py-1.5 shadow-sm font-medium" : "py-1.5 text-slate-500"} onClick={() => setTab("issue")}>Issue Book</button>
            <button className={tab === "add" ? "rounded-md bg-white py-1.5 shadow-sm font-medium" : "py-1.5 text-slate-500"} onClick={() => setTab("add")}>Quick Add Book</button>
          </div>
          {notice && <p className="mt-3 text-sm text-slate-600">{notice}</p>}
          {tab === "issue" ? (
            <form className="mt-3 space-y-2" onSubmit={issueForm.handleSubmit(async (values) => {
              try {
                await api.post("/issues", { user_id: Number(values.user_id), copy_id: Number(values.copy_id) });
                issueForm.reset();
                setNotice("Book issued");
                load();
              } catch (err) {
                setNotice(err.response?.data?.message || "Issue failed");
              }
            })}>
              <input className="field" placeholder="Member ID" {...issueForm.register("user_id", { required: true })} />
              <input className="field" placeholder="Book / Copy ID" {...issueForm.register("copy_id", { required: true })} />
              <button className="btn w-full">Issue copy</button>
            </form>
          ) : (
            <form className="mt-3 space-y-2" onSubmit={bookForm.handleSubmit(async (values) => {
              try {
                await api.post("/books", values);
                bookForm.reset();
                setNotice("Book added to the catalog");
                load();
              } catch (err) {
                setNotice(err.response?.data?.message || "Could not add book");
              }
            })}>
              <input className="field" placeholder="ISBN" {...bookForm.register("isbn", { required: true })} />
              <input className="field" placeholder="Title" {...bookForm.register("title", { required: true })} />
              <button className="btn w-full">Add to catalog</button>
            </form>
          )}
        </div>
      </section>

      <section className="grid xl:grid-cols-2 gap-4">
        <div className="card p-4 h-80">
          <h2 className="font-semibold mb-2">Library Activity Overview</h2>
          <ResponsiveContainer width="100%" height="88%">
            <LineChart data={activity}>
              <CartesianGrid stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 12 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="loans" name="Loans" stroke="#2563eb" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="returns" name="Returns" stroke="#0d9488" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-4">
          <div className="flex items-center mb-3">
            <h2 className="font-semibold">Reservation Queue & Alerts</h2>
            <button className="ml-auto text-sm text-blue-600" onClick={() => navigate("/reservations")}>View all</button>
          </div>
          <ul className="divide-y divide-slate-100">
            {reservations.slice(0, 6).map((row) => (
              <li key={row.id} className="flex items-center gap-3 py-2.5 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="font-medium truncate">{row.book_title}</p>
                  <p className="text-slate-500 truncate">{row.user_name}</p>
                </div>
                <Status value={row.status} />
              </li>
            ))}
            {reservations.length === 0 && <li className="py-6 text-sm text-slate-500">No reservations in the queue.</li>}
          </ul>
        </div>
      </section>
    </div>
  );
}

function Kpi({ label, value, hint }) {
  return (
    <article className="card p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-blue-50 text-blue-600 text-xs font-semibold">↑</span>
      </div>
      <p className="mt-3 text-2xl font-semibold tabular-nums">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{hint}</p>
    </article>
  );
}

function LoanTable({ rows }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500 border-b border-slate-100">
            <th className="py-2 pr-3 font-medium">Member</th>
            <th className="py-2 pr-3 font-medium">Book</th>
            <th className="py-2 pr-3 font-medium">Issue</th>
            <th className="py-2 pr-3 font-medium">Due</th>
            <th className="py-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-b border-slate-100 last:border-0">
              <td className="py-2.5 pr-3">
                <span className="font-medium">{row.user_name || "Member"}</span>
                <span className="block text-xs text-slate-500 tabular-nums">#{row.user_id}</span>
              </td>
              <td className="py-2.5 pr-3">
                <span className="inline-flex items-center gap-2">
                  <span className="grid h-8 w-6 place-items-center rounded bg-slate-100 text-[10px] text-slate-500">Bk</span>
                  <span>{row.book_title}</span>
                </span>
              </td>
              <td className="py-2.5 pr-3 tabular-nums text-slate-600">{row.issued_at?.slice(0, 10)}</td>
              <td className="py-2.5 pr-3 tabular-nums text-slate-600">{row.due_at?.slice(0, 10)}</td>
              <td className="py-2.5"><Status value={loanStatus(row)} /></td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr><td className="py-8 text-slate-500" colSpan={5}>No loans yet.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

function loanStatus(row) {
  if (row.status === "returned" || row.returned_at) return "Returned";
  const due = row.due_at?.slice(0, 10);
  const today = new Date().toISOString().slice(0, 10);
  if (due && due < today) return "Overdue";
  if (due === today) return "Due Today";
  return "On Time";
}

function Status({ value }) {
  const key = String(value || "").toLowerCase();
  const styles = {
    "on time": "bg-emerald-50 text-emerald-700",
    "due today": "bg-amber-50 text-amber-700",
    overdue: "bg-red-50 text-red-700",
    returned: "bg-slate-100 text-slate-600",
    pending: "bg-amber-50 text-amber-700",
    approved: "bg-blue-50 text-blue-700",
    ready: "bg-emerald-50 text-emerald-700",
    rejected: "bg-slate-100 text-slate-600",
  };
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${styles[key] || "bg-slate-100 text-slate-600"}`}>{value}</span>;
}

function bucketActivity(issues) {
  const buckets = new Map();
  for (const row of issues) {
    const issued = monthKey(row.issued_at);
    if (issued) {
      const bucket = buckets.get(issued) || { label: issued, loans: 0, returns: 0 };
      bucket.loans += 1;
      buckets.set(issued, bucket);
    }
    const returned = monthKey(row.returned_at);
    if (returned) {
      const bucket = buckets.get(returned) || { label: returned, loans: 0, returns: 0 };
      bucket.returns += 1;
      buckets.set(returned, bucket);
    }
  }
  const series = [...buckets.values()].sort((a, b) => a.label.localeCompare(b.label)).slice(-6);
  return series.length ? series : [{ label: "Now", loans: 0, returns: 0 }];
}

function monthKey(value) {
  if (!value) return "";
  return value.slice(0, 7);
}
