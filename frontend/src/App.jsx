import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import Shell from "./layouts/Shell";
import Books from "./pages/Books";
import Dashboard from "./pages/Dashboard";
import Fines from "./pages/Fines";
import Issues from "./pages/Issues";
import Login from "./pages/Login";
import Reservations from "./pages/Reservations";
import Settings from "./pages/Settings";
import Users from "./pages/Users";

function Guard({ children, roles }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Guard><Shell /></Guard>}>
        <Route index element={<Dashboard />} />
        <Route path="books" element={<Books />} />
        <Route path="issues" element={<Issues />} />
        <Route path="reservations" element={<Reservations />} />
        <Route path="fines" element={<Fines />} />
        <Route path="users" element={<Guard roles={["admin"]}><Users /></Guard>} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  );
}
