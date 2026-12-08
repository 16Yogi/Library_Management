import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import api from "../api/client";

const fields = [
  { name: "full_name", label: "Full Name", type: "text" },
  { name: "email", label: "Email", type: "email" },
  { name: "password", label: "Password", type: "password" },
  { name: "member_code", label: "Member Code", type: "text" },
];

export default function Users() {
  const [rows, setRows] = useState([]);
  const [message, setMessage] = useState("");
  const { register, handleSubmit, reset } = useForm({ defaultValues: { role: "student" } });
  function load() { api.get("/users").then((res) => setRows(res.data.items)); }
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-4">
      {message && <p className="text-sm text-slate-600">{message}</p>}
      <form className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleSubmit(async (values) => {
        try {
          await api.post("/users", values);
          reset();
          setMessage("Member created");
          load();
        } catch (err) {
          setMessage(err.response?.data?.message || "Could not create member");
        }
      })}>
        <h2 className="mb-4 text-base font-semibold">Create Member</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {fields.map((field) => (
            <label key={field.name} className="block text-sm font-medium text-slate-700">
              {field.label}
              <input className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-normal outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20" type={field.type} {...register(field.name, { required: true })} />
            </label>
          ))}
          <label className="block text-sm font-medium text-slate-700">
            Role
            <select className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-normal outline-none focus:border-blue-600" {...register("role")}>
              <option value="student">Student</option>
              <option value="teacher">Teacher</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <div className="flex items-end">
            <button className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">Create member</button>
          </div>
        </div>
      </form>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-base font-semibold">Members</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-500">
              <th className="py-2 font-medium">Name</th>
              <th className="font-medium">Email</th>
              <th className="font-medium">Role</th>
              <th className="font-medium">Code</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-b border-slate-100 last:border-0">
                <td className="py-3">{row.full_name} <span className="text-slate-400">#{row.id}</span></td>
                <td>{row.email}</td>
                <td className="capitalize">{row.role}</td>
                <td className="tabular-nums">{row.member_code}</td>
                <td>
                  <button
                    className={`rounded-md px-3 py-1 ${row.is_active ? "text-rose-600 hover:bg-rose-50" : "text-blue-600 hover:bg-blue-50"}`}
                    onClick={async () => { await api.patch(`/users/${row.id}/status`, { is_active: !row.is_active }); load(); }}
                  >
                    {row.is_active ? "Deactivate" : "Activate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
