import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import type { Project } from "@/lib/projects-api";
import { listProjects } from "@/lib/projects-api";

interface ProjectContextType {
  projects: Project[];
  activeProject: Project | null;
  activeProjectId: number | null;
  setActiveProjectId: (id: number | null) => void;
  refreshProjects: () => Promise<void>;
  loading: boolean;
}

const ProjectContext = createContext<ProjectContextType>({
  projects: [],
  activeProject: null,
  activeProjectId: null,
  setActiveProjectId: () => {},
  refreshProjects: async () => {},
  loading: false,
});

const STORAGE_KEY = "cw_active_project_id";

export function ProjectProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectIdState] = useState<number | null>(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? Number(stored) : null;
  });
  const [loading, setLoading] = useState(false);

  const refreshProjects = useCallback(async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem("token");
      if (!token) return;
      const data = await listProjects();
      setProjects(data.projects);
    } catch (err) {
      console.error("Failed to load projects:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProjects();
  }, [refreshProjects]);

  const setActiveProjectId = useCallback((id: number | null) => {
    setActiveProjectIdState(id);
    if (id === null) {
      localStorage.removeItem(STORAGE_KEY);
    } else {
      localStorage.setItem(STORAGE_KEY, String(id));
    }
  }, []);

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? null;

  // If stored project doesn't exist in list, clear it
  useEffect(() => {
    if (activeProjectId && projects.length > 0 && !activeProject) {
      setActiveProjectId(null);
    }
  }, [activeProjectId, projects, activeProject, setActiveProjectId]);

  return (
    <ProjectContext.Provider
      value={{
        projects,
        activeProject,
        activeProjectId,
        setActiveProjectId,
        refreshProjects,
        loading,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useProjectContext() {
  return useContext(ProjectContext);
}
