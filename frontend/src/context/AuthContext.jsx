import React, { createContext, useContext, useEffect, useState } from "react";
import api, { tokenStorage } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => tokenStorage.getUser());
  const [loading, setLoading] = useState(() => Boolean(tokenStorage.getAccess()));

  useEffect(() => {
    const access = tokenStorage.getAccess();
    if (!access) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me/")
      .then(({ data }) => {
        setUser(data);
        tokenStorage.setSession({ user: data });
      })
      .catch(() => {
        tokenStorage.clear();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password, expectedRole) => {
    const payload = { email, password };
    if (expectedRole) payload.expected_role = expectedRole;
    const { data } = await api.post("/auth/login/", payload);
    tokenStorage.setSession({
      access: data.access,
      refresh: data.refresh,
      user: data.user,
    });
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    const refresh = tokenStorage.getRefresh();
    try {
      if (refresh) {
        await api.post("/auth/logout/", { refresh });
      }
    } catch {
      // Ignore network/blacklist errors on client logout
    } finally {
      tokenStorage.clear();
      setUser(null);
    }
  };

  const refreshProfile = async () => {
    const { data } = await api.get("/auth/me/");
    setUser(data);
    tokenStorage.setSession({ user: data });
    return data;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        login,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function roleHomePath(role) {
  if (role === "ADMIN") return "/admin/dashboard";
  if (role === "INSTRUCTOR") return "/instructor/dashboard";
  return "/student/dashboard";
}
