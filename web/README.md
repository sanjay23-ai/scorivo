# Web: Scorivo frontend

Next.js 16 (App Router), Tailwind 4 and Recharts. Pages are server components that read the FastAPI service at
`API_URL` (default `http://127.0.0.1:8000`). Design tokens and component rules: [../DESIGN.md](../DESIGN.md).

```bash
npm install
API_URL=http://127.0.0.1:8077 npm run dev
```
