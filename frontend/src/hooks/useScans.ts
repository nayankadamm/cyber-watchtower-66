import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { scansAPI } from '@/lib/api';
import { toast } from 'sonner';

// Types
export interface Scan {
  id: number;
  user_id: number;
  target_url: string;
  scan_type: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  container_id?: string;
  result?: any; // JSON result containing vulnerabilities and scan data
}

export interface PaginatedScansResponse {
  scans: Scan[];
  total: number;
  page: number;
  page_size: number;
}

export interface Vulnerability {
  id: number;
  scan_id: number;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  title: string;
  description?: string;
  port?: number;
  service?: string;
  cvss_score?: number;
  cve_id?: string;
  remediation?: string;
  created_at: string;
}

export interface NmapResult {
  id: number;
  scan_id: number;
  total_ports_scanned: number;
  open_ports: number;
  closed_ports: number;
  filtered_ports: number;
  host_status: string;
  os_detection?: string;
  created_at: string;
}

interface CreateScanData {
  target_url: string;
  scan_type: string;
}

interface ScansQueryParams {
  my_scans?: boolean;
  status?: string;
  page?: number;
  page_size?: number;
  project_id?: number;
}

// Query Keys
export const scanKeys = {
  all: ['scans'] as const,
  lists: () => [...scanKeys.all, 'list'] as const,
  list: (filters: ScansQueryParams) => [...scanKeys.lists(), filters] as const,
  details: () => [...scanKeys.all, 'detail'] as const,
  detail: (id: number) => [...scanKeys.details(), id] as const,
  vulnerabilities: (id: number) => [...scanKeys.detail(id), 'vulnerabilities'] as const,
  nmapResults: (id: number) => [...scanKeys.detail(id), 'nmap-results'] as const,
};

/**
 * Hook to create a new scan
 */
export const useCreateScan = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ target_url, scan_type }: CreateScanData) => {
      const response = await scansAPI.createScan(target_url, scan_type);
      return response as Scan;
    },
    onSuccess: (data) => {
      // Invalidate scans list to refetch
      queryClient.invalidateQueries({ queryKey: scanKeys.lists() });
      
      toast.success(`Scan #${data.id} started for ${data.target_url}`);
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to create scan');
    },
  });
};

/**
 * Hook to get all scans with optional filters
 * Returns the full paginated response
 */
export const useScans = (params?: ScansQueryParams, options?: { refetchInterval?: number }) => {
  return useQuery({
    queryKey: scanKeys.list(params || {}),
    queryFn: async () => {
      const response = await scansAPI.getAllScans(params);
      return response as PaginatedScansResponse;
    },
    refetchInterval: options?.refetchInterval, // For polling
  });
};

/**
 * Hook to get a single scan by ID with automatic polling if scan is active
 */
export const useScan = (scanId: number | null) => {
  return useQuery({
    queryKey: scanKeys.detail(scanId!),
    queryFn: async () => {
      const response = await scansAPI.getScan(scanId!);
      return response as Scan;
    },
    enabled: scanId !== null,
    refetchInterval: (query) => {
      const data = query.state.data as Scan | undefined;
      // Poll every 2 seconds if scan is pending or running
      if (data && (data.status === 'pending' || data.status === 'running')) {
        return 2000;
      }
      return false; // Stop polling when completed or failed
    },
  });
};

/**
 * Hook to get vulnerabilities for a specific scan
 */
export const useScanVulnerabilities = (scanId: number | null) => {
  return useQuery({
    queryKey: scanKeys.vulnerabilities(scanId!),
    queryFn: async () => {
      // This endpoint doesn't exist yet, using scan detail for now
      const scan = await scansAPI.getScan(scanId!);
      // TODO: Replace with actual vulnerabilities endpoint when available
      // const response = await scansAPI.getVulnerabilities(scanId!);
      return [] as Vulnerability[]; // Placeholder
    },
    enabled: scanId !== null && scanId > 0,
  });
};

/**
 * Hook to delete a scan
 */
export const useDeleteScan = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (scanId: number) => {
      await scansAPI.deleteScan(scanId);
    },
    onSuccess: () => {
      // Invalidate and refetch scans list
      queryClient.invalidateQueries({ queryKey: scanKeys.lists() });
      toast.success('Scan deleted successfully');
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to delete scan');
    },
  });
};

/**
 * Hook to get active (running or pending) scans with real-time updates
 */
export const useActiveScans = () => {
  return useQuery({
    queryKey: scanKeys.list({ my_scans: true, status: 'active' }),
    queryFn: async () => {
      const response = await scansAPI.getAllScans({ my_scans: true });
      const paginatedResponse = response as PaginatedScansResponse;
      // Filter for active scans (pending or running)
      return paginatedResponse.scans.filter(scan => 
        scan.status === 'pending' || scan.status === 'running'
      );
    },
    refetchInterval: 3000, // Poll every 3 seconds for active scans
  });
};

