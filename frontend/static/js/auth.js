// Authentication flows and UI state
const Auth = (() => {
  function isLoggedIn() {
    return !!API.getAccessToken();
  }

  function updateNav() {
    const nav = document.getElementById('nav-auth');
    if (!nav) return;
    nav.innerHTML = '';
    if (!isLoggedIn()) {
      nav.innerHTML = `
        <li class="nav-item">
          <div class="btn-group navbar-btn-group" role="group" aria-label="Auth">
            <a class="btn btn-secondary btn-sm" href="/login">Login</a>
            <a class="btn btn-dark btn-sm" href="/signup">Signup</a>
          </div>
        </li>
      `;
    } else {
      nav.innerHTML = `
        <li class="nav-item dropdown" id="account-dropdown">
          <a class="nav-link dropdown-toggle" href="#" role="button" aria-expanded="false">Account <i class="fa-solid fa-chevron-down" aria-hidden="true"></i></a>
          <ul class="dropdown-menu dropdown-menu-end" role="menu" aria-label="Account">
            <li><a class="dropdown-item" href="/dashboard">Dashboard</a></li>
            <li><a class="dropdown-item" href="#" id="nav-profile">Profile</a></li>
            <li><div class="dropdown-divider" role="separator"></div></li>
            <li><a class="dropdown-item" href="#" id="nav-logout">Logout</a></li>
          </ul>
        </li>`;
      document.getElementById('nav-logout').addEventListener('click', async (e) => {
        e.preventDefault();
        await logout();
      });
      // Dropdown behavior handled globally in ui.js
    }
  }

  async function signup(email, password) {
    const resp = await API.request('/api/v1/auth/signup', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    });
    if (!resp.ok) throw new Error('Signup failed');
    const data = await resp.json();
    UI.toast('Signup successful. Please verify your email.', 'success');
    return data;
  }

  async function login(email, password) {
    const resp = await API.request('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    }, false);
    if (!resp.ok) throw new Error('Login failed');
    const data = await resp.json();
    if (data.access_token) {
      API.setAccessToken(data.access_token);
    }
    UI.toast('Logged in successfully.', 'success');
    window.location.href = '/dashboard';
  }

  async function logout() {
    try { await API.request('/api/v1/auth/logout', { method: 'POST' }); } catch {}
    API.setAccessToken(null);
    UI.toast('Logged out.', 'info');
    window.location.href = '/';
  }

  function attachForms() {
    // Signup
    const signupForm = document.getElementById('signup-form');
    if (signupForm) {
      signupForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (!signupForm.checkValidity()) { signupForm.classList.add('was-validated'); return; }
        const email = document.getElementById('signup-email').value.trim();
        const password = document.getElementById('signup-password').value;
        try {
          await signup(email, password);
          window.location.href = '/login';
        } catch (err) { UI.toast(err.message || 'Signup failed', 'error'); }
      });
    }

    // Login
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
      loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (!loginForm.checkValidity()) { loginForm.classList.add('was-validated'); return; }
        const email = document.getElementById('login-email').value.trim();
        const password = document.getElementById('login-password').value;
        try { await login(email, password); } catch (err) { UI.toast(err.message || 'Login failed', 'error'); }
      });
    }

    // Dashboard user info example
    const userInfo = document.getElementById('user-info');
    if (userInfo && isLoggedIn()) {
      userInfo.innerText = 'Logged in. Your token is stored securely in memory/localStorage.';
    } else if (userInfo) {
      userInfo.innerText = 'Please log in to view dashboard.';
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    updateNav();
    attachForms();
  });

  return { updateNav, signup, login, logout, isLoggedIn };
})();
