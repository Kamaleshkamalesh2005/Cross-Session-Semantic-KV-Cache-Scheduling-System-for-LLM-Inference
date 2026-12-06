import { Layers, Terminal, Cpu, Database } from 'lucide-react';
import { Card } from '../components/Card';
import { API_BASE_URL } from '../api/client';

const STACK_GROUPS = [
  {
    title: 'Frontend Layer',
    icon: Layers,
    items: [
      'React.js + Vite',
      'Tailwind CSS',
      'Axios HTTP Client',
      'React Router v6',
      'Recharts Visualization',
      'Lucide React Icons',
    ],
  },
  {
    title: 'Backend & ML Stack',
    icon: Terminal,
    items: [
      'Python + FastAPI + Uvicorn',
      'Pydantic v2 + pydantic-settings',
      'NumPy',
      'Scikit-learn',
      'Sentence Transformers',
    ],
  },
  {
    title: 'Storage & LLM Runtime',
    icon: Cpu,
    items: [
      'SQLite (WAL mode)',
      'Ollama Local Runtime',
      'Llama 3.2 1B (llama3.2:1b)',
    ],
  },
];

export function ArchitecturePage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">
          Configured Technology Stack &amp; Endpoints
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Active client configuration pointing to{' '}
          <span className="font-mono text-indigo-300">{API_BASE_URL}</span>
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {STACK_GROUPS.map((group) => (
          <Card key={group.title} title={group.title} icon={group.icon}>
            <ul className="space-y-2 text-sm text-slate-300">
              {group.items.map((item) => (
                <li key={item} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-indigo-400" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>

      <Card
        title="Active API Routes"
        subtitle="Currently implemented backend endpoints"
        icon={Database}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-4 font-medium">Method</th>
                <th className="py-2 pr-4 font-medium">Path</th>
                <th className="py-2 font-medium">Purpose</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-200">
              <tr>
                <td className="py-2.5 pr-4 font-mono text-emerald-400">GET</td>
                <td className="py-2.5 pr-4 font-mono">/api/health</td>
                <td className="py-2.5 text-slate-300">
                  Verifies FastAPI runtime, SQLite query execution, and Ollama reachability.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
