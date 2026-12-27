import React, { useEffect, useState } from "react";
import { Plus, Search, UserX, Edit3 } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, Modal, PageHeader, Spinner } from "../../components/common/UI";

const EMPTY_FORM = {
  email: "",
  full_name: "",
  role: "STUDENT",
  roll_number: "",
  department: "",
  password: "",
  is_active: true,
};

export default function AdminUsers() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [msg, setMsg] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const loadUsers = async () => {
    setLoading(true);
    try {
      const params = {};
      if (search.trim()) params.search = search.trim();
      if (roleFilter) params.role = roleFilter;
      const { data } = await api.get("/admin/users/", { params });
      setUsers(unwrapList(data));
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(loadUsers, 250);
    return () => clearTimeout(t);
  }, [search, roleFilter]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (u) => {
    setEditing(u);
    setForm({
      email: u.email,
      full_name: u.full_name,
      role: u.role,
      roll_number: u.roll_number || "",
      department: u.department || "",
      password: "",
      is_active: u.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      const payload = { ...form };
      if (!payload.roll_number) payload.roll_number = null;
      if (editing && !payload.password) delete payload.password;
      if (editing) {
        await api.patch(`/admin/users/${editing.id}/`, payload);
        setMsg({ type: "success", text: `Updated ${payload.full_name}.` });
      } else {
        await api.post("/admin/users/", payload);
        setMsg({ type: "success", text: `Created user ${payload.full_name}.` });
      }
      setModalOpen(false);
      loadUsers();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  const handleDeactivate = async (u) => {
    if (!window.confirm(`Deactivate ${u.full_name}? Their historical records will be preserved.`)) return;
    try {
      await api.delete(`/admin/users/${u.id}/`);
      setMsg({ type: "success", text: `${u.full_name} deactivated.` });
      loadUsers();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div>
      <PageHeader
        title="User Management"
        subtitle="Manage students, instructors, and admin accounts."
        actions={
          <button onClick={openCreate} className="btn-primary">
            <Plus className="w-4 h-4" /> Add User
          </button>
        }
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      <div className="card p-4 mb-5 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            className="input-field pl-9"
            placeholder="Search by name, email, roll number, or department..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input-field sm:w-48" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
          <option value="">All Roles</option>
          <option value="ADMIN">Admin</option>
          <option value="INSTRUCTOR">Instructor</option>
          <option value="STUDENT">Student</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <Spinner />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3">Name</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Roll No / Dept</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-semibold text-slate-900">{u.full_name}</td>
                    <td className="px-5 py-3.5 text-slate-600">{u.email}</td>
                    <td className="px-5 py-3.5"><Badge status={u.role} /></td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {u.roll_number || "—"} {u.department ? `· ${u.department}` : ""}
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge status={u.is_active ? "ACTIVE" : "DROPPED"}>{u.is_active ? "Active" : "Inactive"}</Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right space-x-2 whitespace-nowrap">
                      <button onClick={() => openEdit(u)} className="text-slate-600 hover:text-brand-600 p-1.5 rounded-lg hover:bg-slate-100" title="Edit">
                        <Edit3 className="w-4 h-4" />
                      </button>
                      {u.is_active && (
                        <button onClick={() => handleDeactivate(u)} className="text-slate-500 hover:text-rose-600 p-1.5 rounded-lg hover:bg-rose-50" title="Deactivate">
                          <UserX className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit User" : "Create New User"}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">Full Name</label>
              <input className="input-field" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Role</label>
              <select className="input-field" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="STUDENT">Student</option>
                <option value="INSTRUCTOR">Instructor</option>
                <option value="ADMIN">Admin</option>
              </select>
            </div>
          </div>
          <div>
            <label className="label-text">Email</label>
            <input type="email" className="input-field" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">Roll Number (optional)</label>
              <input className="input-field" value={form.roll_number} onChange={(e) => setForm({ ...form, roll_number: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Department</label>
              <input className="input-field" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label-text">{editing ? "New Password (leave blank to keep)" : "Password"}</label>
            <input type="password" className="input-field" required={!editing} minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          {editing && (
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Account is active
            </label>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">{saving ? "Saving..." : "Save User"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
