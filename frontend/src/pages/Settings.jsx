import { useAuth } from "../context/AuthContext";

export default function Settings() {
  const { user } = useAuth();
  return (
    <div className="card max-w-xl p-5 space-y-3">
      <h2 className="text-lg font-semibold">Settings</h2>
      <p className="text-sm text-slate-500">Signed-in circulation account.</p>
      <dl className="grid grid-cols-[120px_1fr] gap-y-2 text-sm">
        <dt className="text-slate-500">Name</dt>
        <dd>{user.full_name}</dd>
        <dt className="text-slate-500">Email</dt>
        <dd className="tabular-nums">{user.email}</dd>
        <dt className="text-slate-500">Role</dt>
        <dd className="capitalize">{user.role}</dd>
      </dl>
    </div>
  );
}
