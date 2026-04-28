import axios, {InternalAxiosRequestConfig} from 'axios';
import {Platform} from 'react-native';

// In a real app, this would come from environment variables
const API_BASE_URL = 'https://api.healthcopilot.example.com/v1';

/**
 * Configure Axios instance with security best practices:
 * 1. Request timeouts to prevent hanging
 * 2. Auth interceptors for JWT injection
 * 3. Custom headers for audit trailing
 * 4. PII protection in logs (if logging middleware is added)
 */
export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
    'X-Client-Platform': Platform.OS,
    'X-App-Version': '1.0.0',
  },
});

/**
 * Request interceptor to inject Authorization header.
 * Demonstrates secure token management.
 */
apiClient.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    // In production, fetch JWT from secure storage (e.g., Keychain/Keystore)
    const token = 'placeholder_jwt_token'; 
    
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    
    return config;
  },
  error => {
    return Promise.reject(error);
  },
);

/**
 * Response interceptor for centralized error handling.
 * Handles 401 Unauthorized for token refresh logic.
 */
apiClient.interceptors.response.use(
  response => response,
  async error => {
    const originalRequest = error.config;
    
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      
      try {
        // Attempt token refresh logic here
        // const newToken = await refreshToken();
        // originalRequest.headers.Authorization = `Bearer ${newToken}`;
        // return apiClient(originalRequest);
      } catch (refreshError) {
        // Redirect to login if refresh fails
        return Promise.reject(refreshError);
      }
    }
    
    return Promise.reject(error);
  },
);
