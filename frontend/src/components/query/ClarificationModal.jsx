import { useState } from 'react';
import { HelpCircle, ArrowRight } from 'lucide-react';
import useQuery from '../../hooks/useQuery';
import useQueryStore from '../../store/queryStore';

export default function ClarificationModal() {
  const [answer, setAnswer] = useState('');
  const { clarify } = useQuery();
  const { isLoading, clarificationQuestion, originalQuery } = useQueryStore();

  const handleSubmit = async () => {
    if (!answer.trim() || isLoading) return;
    await clarify(answer.trim());
    setAnswer('');
  };

  return (
    <div className="card p-5 border-l-4 border-amber-400 fade-in">
      <div className="flex items-start gap-3 mb-4">
        <div className="p-2 rounded-lg bg-amber-50 flex-shrink-0">
          <HelpCircle className="w-5 h-5 text-amber-500" />
        </div>
        <div>
          <p className="text-xs font-medium text-amber-600 uppercase tracking-wide mb-1">
            Clarification needed
          </p>
          <p className="text-sm text-slate-700 font-medium leading-relaxed">
            {clarificationQuestion}
          </p>
          {originalQuery && (
            <p className="mt-1 text-xs text-slate-400">
              Original: "{originalQuery}"
            </p>
          )}
        </div>
      </div>

      <div className="flex gap-2">
        <input
          type="text"
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
          placeholder="Type your answer…"
          className="input flex-1 text-sm"
          autoFocus
        />
        <button
          onClick={handleSubmit}
          disabled={!answer.trim() || isLoading}
          className="btn btn-primary btn-sm"
        >
          <ArrowRight className="w-3.5 h-3.5" />
          Continue
        </button>
      </div>
    </div>
  );
}
