import os

frontend_dirs = [
    "frontend",
    "frontend/public",
    "frontend/src",
    "frontend/src/assets",
    "frontend/src/components",
    "frontend/src/pages",
    "frontend/src/routes",
    "frontend/src/store",
]

for d in frontend_dirs:
    os.makedirs(d, exist_ok=True)

# package.json
package_json = """{
  "name": "frontend",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "lint": "eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.22.0",
    "axios": "^1.6.7",
    "tailwindcss": "^3.4.1"
  },
  "devDependencies": {
    "@types/react": "^18.2.43",
    "@types/react-dom": "^18.2.17",
    "@typescript-eslint/eslint-plugin": "^6.14.0",
    "@typescript-eslint/parser": "^6.14.0",
    "@vitejs/plugin-react": "^4.2.1",
    "eslint": "^8.55.0",
    "eslint-plugin-react-hooks": "^4.6.0",
    "eslint-plugin-react-refresh": "^0.4.5",
    "typescript": "^5.2.2",
    "vite": "^5.0.8",
    "autoprefixer": "^10.4.17",
    "postcss": "^8.4.35"
  }
}
"""
with open("frontend/package.json", "w", encoding="utf-8") as f:
    f.write(package_json)

# vite.config.ts
vite_config = """import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, '')
      }
    }
  }
})
"""
with open("frontend/vite.config.ts", "w", encoding="utf-8") as f:
    f.write(vite_config)

# tsconfig.json
tsconfig = """{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
"""
with open("frontend/tsconfig.json", "w", encoding="utf-8") as f:
    f.write(tsconfig)

with open("frontend/tsconfig.node.json", "w", encoding="utf-8") as f:
    f.write('{\n  "compilerOptions": {\n    "composite": true,\n    "skipLibCheck": true,\n    "module": "ESNext",\n    "moduleResolution": "bundler",\n    "allowSyntheticDefaultImports": true\n  },\n  "include": ["vite.config.ts"]\n}')

# index.html
index_html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Smart Resume QA System</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
"""
with open("frontend/index.html", "w", encoding="utf-8") as f:
    f.write(index_html)

# tailwind.config.js
tailwind_config = """/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
"""
with open("frontend/tailwind.config.js", "w", encoding="utf-8") as f:
    f.write(tailwind_config)

# postcss.config.js
postcss_config = """export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
"""
with open("frontend/postcss.config.js", "w", encoding="utf-8") as f:
    f.write(postcss_config)

# src/main.tsx
main_tsx = """import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.tsx'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
"""
with open("frontend/src/main.tsx", "w", encoding="utf-8") as f:
    f.write(main_tsx)

# src/index.css
index_css = """@tailwind base;
@tailwind components;
@tailwind utilities;
"""
with open("frontend/src/index.css", "w", encoding="utf-8") as f:
    f.write(index_css)

# src/App.tsx
app_tsx = """import React, from 'react'

function App() {
  return (
    <div className="min-h-screen bg-gray-100 flex flex-col items-center justify-center">
      <header className="bg-white shadow w-full p-4 flex justify-between items-center">
        <h1 className="text-xl font-bold text-gray-800">简历智能问答系统</h1>
      </header>
      <main className="flex-1 w-full max-w-6xl p-4 flex gap-4">
        <section className="flex-1 bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-semibold border-b pb-2 mb-4">左侧：简历视图</h2>
          <div className="text-gray-500">（简历内容与结构化信息展示区）</div>
        </section>
        <section className="flex-1 bg-white shadow rounded-lg p-6 flex flex-col">
          <h2 className="text-lg font-semibold border-b pb-2 mb-4">右侧：智能问答 (Agent 流式输出)</h2>
          <div className="flex-1 text-gray-500">（对话流展示区）</div>
          <div className="mt-4">
            <input type="text" placeholder="输入问题..." className="w-full border rounded p-2" disabled />
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
"""
with open("frontend/src/App.tsx", "w", encoding="utf-8") as f:
    f.write(app_tsx)

print("Frontend initialized.")
