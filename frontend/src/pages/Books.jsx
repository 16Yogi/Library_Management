import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router-dom";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Books() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  const [data, setData] = useState({ items: [] });
  const [message, setMessage] = useState("");
  const { register, handleSubmit, reset } = useForm();

  function load(search = q) {
    api.get("/books", { params: { q: search } }).then((res) => setData(res.data));
  }
  useEffect(() => { load(params.get("q") || ""); }, [params]);

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <input className="field" placeholder="Title, ISBN, or author" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn" onClick={() => load(q)}>Search</button>
      </div>
      {message && <p className="text-sm">{message}</p>}
      {user.role === "admin" && (
        <form className="card grid md:grid-cols-4 gap-2 p-3" onSubmit={handleSubmit(async (values) => {
          await api.post("/books", values);
          reset();
          setMessage("Book added");
          load("");
        })}>
          <input className="border rounded px-2 py-1" placeholder="ISBN" {...register("isbn", { required: true })} />
          <input className="border rounded px-2 py-1" placeholder="Title" {...register("title", { required: true })} />
          <input className="border rounded px-2 py-1" placeholder="Replacement cost" {...register("replacement_cost")} />
          <button className="btn">Add book</button>
        </form>
      )}
      <div className="grid md:grid-cols-2 gap-3">
        {data.items.map((book) => (
          <article key={book.id} className="card p-4">
            <h3 className="font-medium">{book.title}</h3>
            <p className="text-sm text-stone-500">{book.isbn} · {book.authors.map((a) => a.name).join(", ") || "No author"}</p>
            <p className="text-sm mt-2">{book.available_count} available / {book.copy_count} copies</p>
            {user.role === "admin" ? <CopyForm bookId={book.id} onDone={() => { setMessage("Copy added"); load(q); }} /> : (
              <button className="mt-3 text-sm underline" onClick={async () => {
                try {
                  await api.post("/reservations", { book_id: book.id });
                  setMessage("Reservation requested");
                } catch (err) {
                  setMessage(err.response?.data?.message || "Could not reserve");
                }
              }}>Reserve when unavailable</button>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

function CopyForm({ bookId, onDone }) {
  const { register, handleSubmit, reset } = useForm();
  const [branches, setBranches] = useState([]);
  useEffect(() => { api.get("/branches").then((res) => setBranches(res.data)); }, []);
  return (
    <form className="mt-3 grid grid-cols-2 gap-2" onSubmit={handleSubmit(async (values) => {
      await api.post(`/books/${bookId}/copies`, { ...values, branch_id: Number(values.branch_id) });
      reset();
      onDone();
    })}>
      <input className="border rounded px-2 py-1" placeholder="Accession" {...register("accession_number", { required: true })} />
      <input className="border rounded px-2 py-1" placeholder="Barcode" {...register("barcode", { required: true })} />
      <select className="border rounded px-2 py-1" {...register("branch_id", { required: true })}>
        <option value="">Branch</option>
        {branches.map((branch) => <option key={branch.id} value={branch.id}>{branch.name}</option>)}
      </select>
      <button className="border rounded">Add copy</button>
    </form>
  );
}
