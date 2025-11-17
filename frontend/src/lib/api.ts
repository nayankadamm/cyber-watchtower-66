// API Configuration and Service Layer
const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// Helper function to get auth headers
const getAuthHeaders = () => {
  const token = localStorage.getItem("token");
  return {
    "Content-Type": "application/json",
    ...(token && { Authorization: `Bearer ${token}` }),
  };
};

// Error handler
const handleResponse = async (response: Response) => {
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "An error occurred" }));
    throw new Error(error.detail || `HTTP ${response.status}: ${response.statusText}`);
  }
  return response.json();
};

// Authentication API
export const authAPI = {
  // Register new user
  register: async (email: string, password: string, full_name: string) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, full_name }),
    });
    return handleResponse(response);
  },

  // Login user
  login: async (email: string, password: string) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    return handleResponse(response);
  },

  // Get current user info
  getCurrentUser: async () => {
    const response = await fetch(`${API_BASE_URL}/api/v1/users/me`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(response);
  },
};

// Scans API
export const scansAPI = {
  // Create a new scan
  createScan: async (target_url: string, scan_type: string) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/scans`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({ target_url, scan_type }),
    });
    return handleResponse(response);
  },

  // Get all scans
  getAllScans: async (params?: {
    my_scans?: boolean;
    status?: string;
    page?: number;
    page_size?: number;
  }) => {
    const queryParams = new URLSearchParams();
    if (params?.my_scans) queryParams.set("my_scans", "true");
    if (params?.status) queryParams.set("status", params.status);
    if (params?.page) queryParams.set("page", params.page.toString());
    if (params?.page_size) queryParams.set("page_size", params.page_size.toString());

    const response = await fetch(
      `${API_BASE_URL}/api/v1/scans?${queryParams.toString()}`,
      { headers: getAuthHeaders() }
    );
    return handleResponse(response);
  },

  // Get single scan by ID
  getScan: async (scanId: number) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/scans/${scanId}`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(response);
  },

  // Update scan
  updateScan: async (scanId: number, data: any) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/scans/${scanId}`, {
      method: "PUT",
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(response);
  },

  // Delete scan
  deleteScan: async (scanId: number) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/scans/${scanId}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
    return handleResponse(response);
  },
};

// Users API
export const usersAPI = {
  // Get current user profile
  getProfile: async () => {
    const response = await fetch(`${API_BASE_URL}/api/v1/users/me`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(response);
  },

  // Update user profile
  updateProfile: async (data: { full_name?: string; email?: string }) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/users/me`, {
      method: "PUT",
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(response);
  },

  // Get all users (admin)
  getAllUsers: async (page: number = 1, page_size: number = 20) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/users?page=${page}&page_size=${page_size}`,
      { headers: getAuthHeaders() }
    );
    return handleResponse(response);
  },
};

// Health check
export const healthCheck = async () => {
  const response = await fetch(`${API_BASE_URL}/health`);
  return handleResponse(response);
};

export default {
  auth: authAPI,
  scans: scansAPI,
  users: usersAPI,
  healthCheck,
};
