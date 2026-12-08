import { useEffect, useState } from "react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Fines() {
  const { user } = useAuth();
  const [data, setData] = useState({ items: [], balance: "0" });
  function load() { api.get("/fines").then((res) => setData(res.data)); }
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-3">
      <p>Balance: {data.balance ?? "see each row"}</p>
      <table className="card w-full text-sm overflow-hidden">
        <thead><tr className="text-left border-b"><th className="p-2">Type</th><th>Amount</th><th>Balance</th><th>Date</th><th></th></tr></thead>
        <tbody>
          {data.items.map((row) => (
            <tr key={row.id} className="border-b">
              <td className="p-2">{row.fine_type}</td>
              <td>{row.amount}</td>
              <td>{row.balance}</td>
              <td>{row.charge_date}</td>
              <td>
                {user.role === "admin" && Number(row.balance) > 0 && (
                  <button className="underline" onClick={async () => { await api.post(`/fines/${row.id}/payments`, { amount: row.balance, method: "cash" }); load(); }}>Record full payment</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
