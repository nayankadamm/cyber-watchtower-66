import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { authAPI } from '@/lib/api';
import { toast } from 'sonner';
import { useNavigate } from 'react-router-dom';

// Types
interface LoginCredentials {
  email: string;
  password: string;
}

interface RegisterData {
  email: string;
  password: string;
  full_name: string;
}

interface AuthResponse {
  access_token: string;
  token_type: string;
}

interface User {
  id: number;
  email: string;
  full_name?: string;
  created_at: string;
}

// Query Keys
export const authKeys = {
  currentUser: ['currentUser'] as const,
};

/**
 * Hook for user login
 */
export const useLogin = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ email, password }: LoginCredentials) => {
      const response = await authAPI.login(email, password);
      return { ...response, email } as AuthResponse & { email: string };
    },
    onSuccess: (data) => {
      console.log('Login success, storing token and user data');
      
      // Store token
      localStorage.setItem('token', data.access_token);
      
      // Store user info for Header compatibility
      localStorage.setItem('user', JSON.stringify({ email: data.email }));
      
      console.log('Token stored, navigating to dashboard...');
      
      // Invalidate current user query to refetch
      queryClient.invalidateQueries({ queryKey: authKeys.currentUser });
      
      toast.success('Login successful!');
      
      // Force page reload to ensure clean state
      window.location.href = '/dashboard';
    },
    onError: (error: Error) => {
      console.error('Login error:', error);
      toast.error(error.message || 'Login failed');
    },
  });
};

/**
 * Hook for user registration
 */
export const useRegister = () => {
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async ({ email, password, full_name }: RegisterData) => {
      return await authAPI.register(email, password, full_name);
    },
    onSuccess: () => {
      toast.success('Registration successful! Please login.');
      navigate('/login');
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Registration failed');
    },
  });
};

/**
 * Hook to get current authenticated user
 */
export const useCurrentUser = () => {
  const token = localStorage.getItem('token');

  return useQuery({
    queryKey: authKeys.currentUser,
    queryFn: async () => {
      const response = await authAPI.getCurrentUser();
      return response as User;
    },
    enabled: !!token, // Only run if token exists
    retry: false,
    staleTime: 1000 * 60 * 10, // 10 minutes
  });
};

/**
 * Hook for logout
 */
export const useLogout = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return () => {
    // Clear token
    localStorage.removeItem('token');
    
    // Clear all queries
    queryClient.clear();
    
    toast.success('Logged out successfully');
    navigate('/login');
  };
};
