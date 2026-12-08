import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Issues() {
  const { user } = useAuth();
  const [rows, setRows] = useState([]);
  const [message, setMessage] = useState("");
  const { register, handleSubmit, reset } = useForm();
  function load() { api.get("/issues").then((res) => setRows(res.data.items)); }
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-4">
      {message && <p className="text-sm">{message}</p>}
      {user.role === "admin" && (
        <form className="flex flex-wrap gap-2" onSubmit={handleSubmit(async (values) => {
          try {
            await api.post("/issues", { user_id: Number(values.user_id), copy_id: Number(values.copy_id) });
            reset();
            setMessage("Book issued");
            load();
          } catch (err) {
            setMessage(err.response?.data?.message || "Issue failed");
          }
        })}>
          <input className="border rounded px-2 py-1" placeholder="Member id" {...register("user_id", { required: true })} />
          <input className="border rounded px-2 py-1" placeholder="Copy id" {...register("copy_id", { required: true })} />
          <button className="btn">Issue</button>
        </form>
      )}
      <table className="card w-full text-sm overflow-hidden">
        <thead><tr className="text-left border-b"><th className="p-2">Member</th><th>Title</th><th>Due</th><th>Status</th><th></th></tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-b">
              <td className="p-2">{row.user_name}</td>
              <td>{row.book_title}</td>
              <td>{row.due_at.slice(0, 10)}</td>
              <td>{row.status}</td>
              <td className="p-2 space-x-2">
                <button className="underline" onClick={async () => { await api.post(`/issues/${row.id}/renew`); load(); }}>Renew</button>
                {user.role === "admin" && row.status === "issued" && (
                  <button className="underline" onClick={async () => { await api.post(`/issues/${row.id}/return`, { condition: "good" }); load(); }}>Return</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
