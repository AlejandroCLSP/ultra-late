/**
 * UserManager.tsx — Admin user management UI.
 *
 * Features: user list with search/role filter, create user form,
 * inline edit, disable/enable toggle, role assignment dropdown.
 */

import { useCallback, useEffect, useState } from "react";
import { useAuthStore } from "../../store/authStore";

const VALID_ROLES = ["Student", "Teacher", "ElevatedTeacher", "Administrator"] as const;

import { getAuthHeaders, API_BASE } from "../../services/api";

type Role = typeof VALID_ROLES[number];

interface UserRecord {
  id: number;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string | null;
}

interface UserListResponse {
  users: UserRecord[];
}

async function fetchUsers(params: { search?: string; role?: string }): Promise<UserRecord[]> {
  const q = new URLSearchParams();
  if (params.search) q.set("search", params.search);
  if (params.role) q.set("role", params.role);
  const res = await fetch(`${API_BASE}/admin/users?${q}`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function createUser(payload: {
  username: string;
  email: string;
  password: string;
  role: string;
}): Promise<UserRecord> {
  const res = await fetch(`${API_BASE}/admin/users`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed" }));
    throw new Error(err.detail ?? "Create failed");
  }
  return res.json();
}

async function disableUser(id: number): Promise<UserRecord> {
  const res = await fetch(`${API_BASE}/admin/users/${id}/disable`, {
    method: "PUT",
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function enableUser(id: number): Promise<UserRecord> {
  const res = await fetch(`${API_BASE}/admin/users/${id}/enable`, {
    method: "PUT",
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function assignRole(id: number, role: string): Promise<UserRecord> {
  const res = await fetch(`${API_BASE}/admin/users/${id}/role`, {
    method: "PUT",
    headers: getAuthHeaders(),
    body: JSON.stringify({ role }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

const roleColors: Record<Role, string> = {
  Student: "bg-gray-100 text-gray-700",
  Teacher: "bg-blue-100 text-blue-700",
  ElevatedTeacher: "bg-purple-100 text-purple-700",
  Administrator: "bg-red-100 text-red-700",
};

interface UserRowProps {
  user: UserRecord;
  onRefresh: () => void;
  currentUserId?: number;
}

function UserRow({ user, onRefresh, currentUserId }: UserRowProps) {
  const [saving, setSaving] = useState(false);
  const [selectedRole, setSelectedRole] = useState<string>(user.role);
  const [msg, setMsg] = useState<string | null>(null);

  const isSelf = user.id === currentUserId;

  const handleToggle = async () => {
    if (isSelf) return;
    setSaving(true);
    try {
      if (user.is_active) await disableUser(user.id);
      else await enableUser(user.id);
      onRefresh();
    } catch {
      setMsg("Action failed");
    } finally {
      setSaving(false);
    }
  };

  const handleRoleChange = async (newRole: string) => {
    if (isSelf) return;
    setSelectedRole(newRole);
    setSaving(true);
    try {
      await assignRole(user.id, newRole);
      setMsg("Role updated");
      onRefresh();
    } catch {
      setMsg("Failed");
    } finally {
      setSaving(false);
    }
  };

  return (
    <tr className="hover:bg-gray-50">
      <td className="px-4 py-3 text-sm text-gray-900 font-medium">{user.username}</td>
      <td className="px-4 py-3 text-sm text-gray-600">{user.email}</td>
      <td className="px-4 py-3">
        <select
          value={selectedRole}
          onChange={(e) => handleRoleChange(e.target.value)}
          disabled={saving || isSelf}
          aria-label={`Change role for ${user.username}`}
          aria-disabled={isSelf}
          className={`text-xs border border-gray-300 rounded px-2 py-1 ${isSelf ? "opacity-50 cursor-not-allowed" : ""}`}
        >
          {VALID_ROLES.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
        {isSelf && (
          <span className="text-xs text-gray-500 ml-2">Cannot modify your own account</span>
        )}
      </td>
      <td className="px-4 py-3">
        <span className={`text-xs px-2 py-0.5 rounded font-medium ${user.is_active ? "bg-green-100 text-green-700" : "bg-red-100 text-red-600"}`}>
          {user.is_active ? "Active" : "Disabled"}
        </span>
      </td>
      <td className="px-4 py-3 text-xs text-gray-500">
        {user.created_at
          ? new Date(user.created_at).toLocaleDateString("en-GB")
          : "—"}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <button
            onClick={handleToggle}
            disabled={saving || isSelf}
            aria-disabled={isSelf}
            className={`text-xs px-3 py-1 rounded border disabled:opacity-50 ${
              isSelf
                ? "border-gray-200 text-gray-400 opacity-50 cursor-not-allowed"
                : user.is_active
                  ? "border-red-200 text-red-600 hover:bg-red-50"
                  : "border-green-200 text-green-600 hover:bg-green-50"
            }`}
          >
            {user.is_active ? "Disable" : "Enable"}
          </button>
          {msg && <span className="text-xs text-gray-400">{msg}</span>}
        </div>
      </td>
    </tr>
  );
}

interface CreateUserFormProps {
  onCreated: () => void;
}

function CreateUserForm({ onCreated }: CreateUserFormProps) {
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    role: "Teacher" as string,
  });
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await createUser(form);
      setForm({ username: "", email: "", password: "", role: "Teacher" });
      onCreated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create user");
    } finally {
      setCreating(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="border border-gray-200 rounded-lg p-4 bg-white mb-4">
      <h3 className="text-sm font-semibold text-gray-900 mb-3">Create new user</h3>
      <div className="grid grid-cols-2 gap-3 mb-3">
        <div>
          <label className="block text-xs text-gray-500 mb-0.5">Username</label>
          <input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1" />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-0.5">Email</label>
          <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1" />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-0.5">Password</label>
          <input required type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1" />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-0.5">Role</label>
          <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1">
            {VALID_ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
      </div>
      {error && <p className="text-xs text-red-600 mb-2">{error}</p>}
      <button type="submit" disabled={creating}
        className="text-xs bg-blue-600 text-white px-4 py-1.5 rounded hover:bg-blue-700 disabled:opacity-50">
        {creating ? "Creating..." : "Create user"}
      </button>
    </form>
  );
}

export function UserManager() {
  const { user: currentUser } = useAuthStore();
  const [users, setUsers] = useState<UserRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchUsers({ search, role: roleFilter });
      setUsers(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [search, roleFilter]);

  useEffect(() => { load(); }, [load]);

  return (
    <section aria-label="User manager">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">User Manager</h2>
          <p className="text-sm text-gray-500 mt-0.5">{users.length} users</p>
        </div>
        <button
          onClick={() => setShowCreateForm((v) => !v)}
          className="text-sm bg-blue-600 text-white px-4 py-1.5 rounded hover:bg-blue-700"
        >
          {showCreateForm ? "Cancel" : "Create user"}
        </button>
      </div>

      {showCreateForm && <CreateUserForm onCreated={() => { setShowCreateForm(false); load(); }} />}

      {/* Filters */}
      <div className="flex gap-3 mb-4">
        <input
          type="search"
          placeholder="Search username or email..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 text-sm border border-gray-300 rounded px-3 py-1.5"
        />
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1.5"
        >
          <option value="">All roles</option>
          {VALID_ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
      </div>

      {loading && <div className="text-center py-8 text-gray-500">Loading users...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {!loading && (
        users.length === 0 ? (
          <div className="text-center py-12 text-gray-400">No users found.</div>
        ) : (
          <div className="overflow-x-auto rounded border border-gray-200">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  {["Username", "Email", "Role", "Status", "Created", "Actions"].map((h) => (
                    <th key={h} className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 bg-white">
                {users.map((user) => (
                  <UserRow key={user.id} user={user} onRefresh={load} currentUserId={currentUser?.id} />
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </section>
  );
}
