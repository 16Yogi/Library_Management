import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const { register, handleSubmit } = useForm();
  const [error, setError] = useState("");
  if (user) return <Navigate to="/" replace />;

  return (
    <div className="min-h-screen grid place-items-center bg-slate-50 p-4">
      <form className="card w-full max-w-md p-6 space-y-4" onSubmit={handleSubmit(async (values) => {
        setError("");
        try {
          await login(values.email, values.password);
          navigate("/");
        } catch (err) {
          setError(err.response?.data?.message || "Login failed");
        }
      })}>
        <div>
          <p className="text-[11px] tracking-[0.22em] text-slate-400">LIBRARY</p>
          <h1 className="text-2xl font-semibold mt-1">Circulation Admin</h1>
          <p className="text-sm text-slate-500 mt-1">Sign in to the circulation desk.</p>
        </div>
        {error && <p className="text-sm text-red-700">{error}</p>}
        <label className="block text-sm text-slate-700">Email
          <input className="field mt-1" type="email" {...register("email", { required: true })} />
        </label>
        <label className="block text-sm text-slate-700">Password
          <input className="field mt-1" type="password" {...register("password", { required: true })} />
        </label>
        <button className="btn w-full">Continue</button>
      </form>
    </div>
  );
}
