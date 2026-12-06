import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../context/AuthContext';
import ProtectedRoute from '../components/common/ProtectedRoute';
import Login from '../pages/Login';
import Register from '../pages/Register';
import { authApi } from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    authApi: {
      login: vi.fn(),
      register: vi.fn(),
      me: vi.fn(),
    },
  };
});

describe('Authentication UI, Context & ProtectedRoute', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('validates login form and authenticates user via AuthContext', async () => {
    authApi.login.mockResolvedValue({
      access_token: 'jwt-token-123',
      user: { id: 1, email: 'dev@logsage.ai', full_name: 'Dev Engineer' },
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/login']}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/dashboard" element={<div>Dashboard Home</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    // Submit empty -> validation message
    await user.click(screen.getByRole('button', { name: /sign in/i }));
    expect(screen.getByText(/email and password are required/i)).toBeInTheDocument();

    // Valid login
    await user.type(screen.getByLabelText(/email/i), 'dev@logsage.ai');
    await user.type(screen.getByLabelText(/^password$/i), 'StrongPass123!');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText('Dashboard Home')).toBeInTheDocument();
    });
    expect(localStorage.getItem('logsage_token')).toBe('jwt-token-123');
    expect(authApi.me).not.toHaveBeenCalled();
  });

  it('validates register password match and registers user', async () => {
    authApi.register.mockResolvedValue({
      access_token: 'jwt-reg-456',
      user: { id: 2, email: 'new@logsage.ai', full_name: 'New User' },
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/register']}>
        <AuthProvider>
          <Routes>
            <Route path="/register" element={<Register />} />
            <Route path="/dashboard" element={<div>Dashboard Home</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/full name/i), 'New User');
    await user.type(screen.getByLabelText(/email/i), 'new@logsage.ai');
    await user.type(screen.getByLabelText(/^password$/i), 'Secret1234');
    await user.type(screen.getByLabelText(/confirm password/i), 'Mismatch99');
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/confirm password/i));
    await user.type(screen.getByLabelText(/confirm password/i), 'Secret1234');
    await user.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText('Dashboard Home')).toBeInTheDocument();
    });
    expect(authApi.register).toHaveBeenCalledWith({
      full_name: 'New User',
      email: 'new@logsage.ai',
      password: 'Secret1234',
    });
  });

  it('redirects unauthenticated user from ProtectedRoute to /login', async () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Screen</div>} />
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<div>Secret Dashboard</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Login Screen')).toBeInTheDocument();
    });
    expect(screen.queryByText('Secret Dashboard')).not.toBeInTheDocument();
  });
});
