# Token Management & Session Handling

## Problem
JWT tokens have a **30-minute expiration** time (configurable in backend). When tokens expire, API calls return **401 Unauthorized**, causing the app to fail silently with continuous failed requests.

## Solution Implemented

### 1. **Token Expiration Detection** (`api.ts`)

Added `isTokenExpired()` function that:
- Decodes JWT payload without requiring a library
- Checks the `exp` (expiration) claim against current time
- Returns `true` if token is expired or invalid

```typescript
export const isTokenExpired = (token: string): boolean => {
  // Decodes JWT and checks exp claim
  const payload = JSON.parse(atob(token.split('.')[1]));
  return Date.now() >= payload.exp * 1000;
};
```

### 2. **Proactive Token Validation** (`api.ts`)

Added `checkTokenValidity()` function that:
- Checks if token exists in localStorage
- Validates token expiration
- Automatically clears expired tokens
- Returns boolean for easy checking

```typescript
export const checkTokenValidity = (): boolean => {
  const token = localStorage.getItem("token");
  if (!token) return false;
  
  if (isTokenExpired(token)) {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    return false;
  }
  return true;
};
```

### 3. **Pre-Request Token Check** (`getAuthHeaders()`)

Updated `getAuthHeaders()` to:
- Check token expiration **before** making API requests
- Clear expired tokens immediately
- Redirect to login if on protected page
- Prevents unnecessary 401 requests

### 4. **Global 401 Error Handling** (`handleResponse()`)

Enhanced error handler to:
- Detect 401 Unauthorized responses
- Clear authentication data
- Redirect to login page
- Show clear error message: "Session expired. Please login again."

```typescript
if (response.status === 401) {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
  window.location.href = '/login';
  throw new Error('Session expired. Please login again.');
}
```

### 5. **Protected Route Guard** (`ProtectedRoute.tsx`)

Updated `ProtectedRoute` and `PublicRoute` to:
- Use `checkTokenValidity()` instead of just checking token existence
- Validate token on every route render
- Redirect to login if expired
- Save attempted location for post-login redirect

## How It Works

### Before (Problem):
```
User logged in 35 minutes ago
→ Token expired (30 min limit)
→ API call made with expired token
→ 401 Unauthorized response
→ No action taken
→ Continuous failed requests every 3-5 seconds
→ User sees no data, no error message
```

### After (Solution):
```
Scenario 1 - Proactive Check:
→ User navigates to page
→ ProtectedRoute checks token validity
→ Token expired → Clear storage → Redirect to /login
→ User sees login page

Scenario 2 - During API Request:
→ getAuthHeaders() called
→ Token expired → Clear storage → Redirect to /login
→ No API request made

Scenario 3 - API Returns 401:
→ handleResponse() detects 401
→ Clear storage → Redirect to /login
→ Error: "Session expired. Please login again."
```

## Token Lifecycle

```
Login
  ↓
Token Created (exp: now + 30 min)
  ↓
Stored in localStorage
  ↓
Used for API requests
  ↓
[After 30 minutes]
  ↓
Token Expired
  ↓
Next page navigation → ProtectedRoute → Redirect to /login
OR
Next API call → getAuthHeaders() → Redirect to /login
OR
API returns 401 → handleResponse() → Redirect to /login
```

## Configuration

### Backend Token Expiration
**File:** `backend/app/core/security.py`
```python
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
```

To change token expiration:
1. Set `ACCESS_TOKEN_EXPIRE_MINUTES` environment variable
2. Or modify the default value in `security.py`
3. Restart backend server

### Example: 2-hour tokens
```bash
export ACCESS_TOKEN_EXPIRE_MINUTES=120
```

## Future Improvements

### 1. **Token Refresh**
Implement automatic token refresh before expiration:
```typescript
// Check if token expires in < 5 minutes
if (tokenExpiresIn < 5 * 60 * 1000) {
  await refreshToken();
}
```

### 2. **Refresh Token Flow**
Add refresh tokens for long-lived sessions:
- Access token: 30 minutes (for API requests)
- Refresh token: 7 days (stored securely, httpOnly cookie)
- Auto-refresh access token using refresh token

### 3. **Session Warning**
Show warning before session expires:
```typescript
// 5 minutes before expiration
if (tokenExpiresIn < 5 * 60 * 1000) {
  toast.warning('Session expiring soon. Please save your work.');
}
```

### 4. **Activity-Based Expiration**
Extend token on user activity:
- Monitor user interactions
- Request new token if active
- Auto-logout if inactive for 30 minutes

## Testing

### Test Token Expiration:
1. Login to the app
2. In browser console:
```javascript
// Check current token expiration
const token = localStorage.getItem('token');
const payload = JSON.parse(atob(token.split('.')[1]));
const expiresAt = new Date(payload.exp * 1000);
console.log('Token expires at:', expiresAt);

// Force token expiration (for testing)
localStorage.setItem('token', 'expired.token.here');
// Refresh page → should redirect to login
```

### Test Auto-Redirect:
1. Login normally
2. Wait 31 minutes
3. Navigate to any protected page → Should redirect to /login
4. Or let polling continue → First 401 response → Redirect to /login

## Debugging

### Check Token Status:
```javascript
// In browser console
import { isTokenExpired, checkTokenValidity } from '@/lib/api';

const token = localStorage.getItem('token');
console.log('Token exists:', !!token);
console.log('Token expired:', isTokenExpired(token));
console.log('Token valid:', checkTokenValidity());
```

### Monitor 401 Responses:
Open DevTools → Network tab → Filter by "401"
- Should see automatic redirect after first 401
- No continuous 401 requests

## Summary

✅ **Token expiration detection** - Decode JWT and check `exp` claim  
✅ **Proactive validation** - Check before making requests  
✅ **Global error handling** - Auto-redirect on 401  
✅ **Protected routes** - Validate on navigation  
✅ **Clear user feedback** - Error messages on expiration  
✅ **No silent failures** - Every expiration triggers action  

**Result:** Users get redirected to login when token expires, with clear feedback. No more mysterious "not loading" issues or continuous 401 requests.
