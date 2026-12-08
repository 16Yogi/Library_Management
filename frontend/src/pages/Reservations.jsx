import { useEffect, useState } from "react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Reservations() {
  const { user } = useAuth();
  const [rows, setRows] = useState([]);
  function load() { api.get("/reservations").then((res) => setRows(res.data)); }
  useEffect(() => { load(); }, []);
  return (
    <table className="card w-full text-sm overflow-hidden">
      <thead><tr className="text-left border-b"><th className="p-2">Member</th><th>Title</th><th>Status</th><th></th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id} className="border-b">
            <td className="p-2">{row.user_name}</td>
            <td>{row.book_title}</td>
            <td>{row.status}</td>
            <td className="p-2 space-x-2">
              {user.role === "admin" && row.status === "pending" && (
                <>
                  <button className="underline" onClick={async () => { await api.patch(`/reservations/${row.id}/approve`, { note: "Approved" }); load(); }}>Approve</button>
                  <button className="underline" onClick={async () => { await api.patch(`/reservations/${row.id}/reject`, { note: "Rejected" }); load(); }}>Reject</button>
                </>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
