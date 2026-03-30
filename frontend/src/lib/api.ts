// API Configuration and Service Layer
// VITE_API_URL="" → uses relative paths (nginx proxies /api/ to backend)
// VITE_API_URL="http://localhost:8000" → direct calls (local dev without Docker)
export const API_BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// Helper function to decode JWT and check if expired
export const isTokenExpired = (token: string): boolean => {
  try {
    // JWT structure: header.payload.signature
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    
    const payload = JSON.parse(jsonPayload);
    const expiration = payload.exp * 1000; // Convert to milliseconds
    const now = Date.now();
    
    return now >= expiration;
  } catch (error) {
    console.error('Error decoding token:', error);
    return true; // If we can't decode, assume it's expired
  }
};

// Helper function to check token validity and clear if expired
export const checkTokenValidity = (): boolean => {
  const token = localStorage.getItem("token");
  if (!token) return false;
  
  if (isTokenExpired(token)) {
    console.warn('Token expired, clearing localStorage');
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    return false;
  }
  
  return true;
};

// Helper function to get auth headers
const getAuthHeaders = () => {
  const token = localStorage.getItem("token");
  
  // Check if token is expired before making request
  if (token && isTokenExpired(token)) {
    console.warn('Token expired, clearing localStorage');
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
      window.location.href = '/login';
    }
    return { "Content-Type": "application/json" };
  }
  
  return {
    "Content-Type": "application/json",
    ...(token && { Authorization: `Bearer ${token}` }),
  };
};

// Error handler with automatic logout on 401
const handleResponse = async (response: Response) => {
  if (!response.ok) {
    // Handle 401 Unauthorized - token expired or invalid
    if (response.status === 401) {
      console.warn('Authentication failed - token expired or invalid');
      // Clear auth data
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      // Redirect to login page
      if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
        window.location.href = '/login';
      }
      throw new Error('Session expired. Please login again.');
    }
    
    const error = await response.json().catch(() => ({ detail: "An error occurred" }));
    throw new Error(error.detail || `HTTP ${response.status}: ${response.statusText}`);
  }
  return response.json();
};

// Authentication API
export const authAPI = {
  // Register new user
  register: async (email: string, password: string) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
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

// Test Execution API
export const testsAPI = {
  // Execute a single test case
  executeTestCase: async (testCaseId: string, variables?: Record<string, any>, testCaseData?: any) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/tests/execute/${testCaseId}`, {
      method: "POST",
      headers: { ...getAuthHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ variables: variables || {}, test_case: testCaseData }),
    });
    return handleResponse(response);
  },

  // Get test execution task status
  getTaskStatus: async (taskId: string) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/tests/task-status/${taskId}`,
      { headers: getAuthHeaders() }
    );
    return handleResponse(response);
  },

  // Execute all tests for a scan
  executeTestSuite: async (scanId: number) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/tests/execute/scan/${scanId}`,
      {
        method: "POST",
        headers: getAuthHeaders(),
      }
    );
    return handleResponse(response);
  },

  // Get test results for a scan
  getTestResults: async (scanId: number, page: number = 1, page_size: number = 10) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/tests/results/${scanId}?page=${page}&page_size=${page_size}`,
      { headers: getAuthHeaders() }
    );
    return handleResponse(response);
  },

  // Get test statistics for a scan
  getTestStatistics: async (scanId: number) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/tests/statistics/${scanId}`,
      { headers: getAuthHeaders() }
    );
    return handleResponse(response);
  },

  // Get all imported test cases
  getTestCases: async (skip: number = 0, limit: number = 100) => {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/tests/?skip=${skip}&limit=${limit}`,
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
  tests: testsAPI,
  healthCheck,
};
