# Frontend Troubleshooting Guide

## Issue: Page Disappears After Login

### Steps to Debug:

1. **Open Browser Console** (Press F12)
   - Go to Console tab
   - Try logging in
   - Look for errors (red text)

2. **Check Network Tab** (F12 → Network tab)
   - Try logging in
   - Look for the POST request to `/api/v1/auth/login`
   - Check if it returns status 200 with a token

3. **Check Local Storage** (F12 → Application tab → Local Storage)
   - After login, check if these exist:
     - `token` - Should have a long JWT string
     - `user` - Should have `{"email":"your@email.com"}`

4. **Check React Query DevTools**
   - If installed, check for query errors

### Common Issues:

**Issue 1: API URL Not Set**
- Check `.env` file has `VITE_API_URL=http://localhost:8000`
- Restart dev server after changing .env

**Issue 2: Backend Not Running**
- Backend must be running on port 8000
- Test: `curl http://localhost:8000/health` should return JSON

**Issue 3: CORS Error**
- Backend needs to allow frontend origin
- Check backend CORS settings

**Issue 4: Token Not Stored**
- Check console for localStorage errors
- Try in incognito mode (some extensions block localStorage)

### Quick Test:

Open console and run:
```javascript
// Test if localStorage works
localStorage.setItem('test', 'works');
console.log(localStorage.getItem('test'));

// Test if API is reachable
fetch('http://localhost:8000/health')
  .then(r => r.json())
  .then(d => console.log('API Health:', d))
  .catch(e => console.error('API Error:', e));
```

### If Dashboard is Blank:

1. Check if Header component is rendering
2. Check if ScanInput component has errors
3. Check if ActiveScans is trying to fetch with invalid token

### Manual Navigation Test:

After login, try manually typing in URL bar:
- `http://localhost:5173/dashboard`
- Does it show the page?
- If yes, navigation issue
- If no, component crash issue
