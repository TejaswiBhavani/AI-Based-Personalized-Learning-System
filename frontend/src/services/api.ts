import axios from 'axios';
import { auth } from '../firebase/config';

// Local dev talks to Flask on port 5000. The production build is served by
// Flask itself, so it uses same-origin paths unless VITE_API_URL is set.
const API_ORIGIN: string =
    import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:5000' : '');

/** fetch() against the backend with the signed-in user's Firebase token. */
export const apiFetch = async (path: string, init: RequestInit = {}): Promise<Response> => {
    const headers = new Headers(init.headers);
    const token = await auth.currentUser?.getIdToken();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    return fetch(`${API_ORIGIN}${path}`, { ...init, headers });
};

const api = axios.create({
    baseURL: `${API_ORIGIN}/api`,
    headers: {
        'Content-Type': 'application/json',
    },
});

api.interceptors.request.use(async (config) => {
    const token = await auth.currentUser?.getIdToken();
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
});

export const learnerService = {
    getProfile: (id: string) => api.get(`/learners/${id}`),
    switchDomain: (id: string, domain: string) => api.post(`/learners/${id}/switch-domain`, { domain }),
    getAffectiveState: (id: string) => api.get(`/learners/${id}/affective-state`),
    getProgress: (id: string) => api.get(`/learners/${id}/progress`),
    getBadges: (id: string) => api.get(`/learners/${id}/badges`),
    updateSettings: (id: string, data: any) => api.put(`/learners/${id}/settings`, data),
};

export const studyPlanService = {
    generate: (learnerId?: string) => api.post('/study-plans/generate', learnerId ? { learner_id: learnerId } : {}),
    getGraph: (domain: string) => api.get(`/domains/${domain}/graph/visualization`),
    getDomains: () => api.get('/domains'),
    getQuestion: (conceptId: string) => api.get(`/questions/${conceptId}`),
};

export const interactionService = {
    log: (data: any) => api.post('/interactions', data),
};

export default api;
