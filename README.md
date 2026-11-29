# FF LEVEL UP — Frontend

A responsive blue-and-black web dashboard for player profile and play-session tracking.

## Connect it to your Python backend

1. Deploy the Python backend ZIP separately to a Python host/VPS.
2. Copy the public backend URL, for example `https://your-api.example.com`.
3. Open `app.js` and replace:
   `const API_BASE = "https://YOUR-BACKEND-URL";`
   with your actual backend URL. Do not add a trailing slash.
4. Upload `index.html`, `style.css`, and `app.js` to your GitHub repository.
5. Enable GitHub Pages in the repository's Settings → Pages, then open the Pages URL.

## Expected API routes

This frontend expects these routes:
- `POST /api/register` with `{ "email": "...", "password": "..." }`
- `POST /api/login` with `{ "email": "...", "password": "..." }`, returning `{ "token": "..." }`
- `GET /api/profile`
- `PUT /api/profile` with `{ "uid": "...", "level": 1, "xp": 0 }`
- `GET /api/sessions`
- `POST /api/sessions/start`
- `POST /api/sessions/stop`

If your backend ZIP uses different route names or response fields, the frontend and backend need to be aligned before deployment. Enable CORS on the backend for your GitHub Pages origin.

## Important

- This is a progress and session tracker. START SESSION records a session; it does not open, control, or play Free Fire.
- FF LEVEL UP login is separate from the Free Fire account. Never enter or store your Free Fire password in this website.
- Use only a backend URL you control. Keep secrets and signing keys on the backend, never in frontend JavaScript.
