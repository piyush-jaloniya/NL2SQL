/**
 * SessionIndicator — shows when a multi-turn session is active.
 *
 * "New session" button now calls DELETE /api/query/session/{id} to clear
 * the server-side conversation history before resetting local state.
 * Without this, the backend still has the old session data and /refine
 * would use stale context if the user reuses the same session_id.
 */
import { useState } from 'react';
import { MessageSquare, RefreshCw, Loader } from 'lucide-react';
import toast from 'react-hot-toast';
import { queryApi } from '../../services/api';
import useQueryStore from '../../store/queryStore';

export default function SessionIndicator() {
  const [clearing, setClearing] = useState(false);
  const { sessionId, result, clearResult, setSessionId } = useQueryStore();

  if (!sessionId || !result) return null;

  const handleClear = async () => {
    setClearing(true);
    try {
      // Clear server-side session history so /refine doesn't use stale context
      await queryApi.deleteSession(sessionId);
    } catch {
      // Non-fatal — local state is reset regardless
    } finally {
      clearResult();
      setSessionId(null);
      setClearing(false);
      toast.success('New session started');
    }
  };

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-blue-50 border border-blue-200 text-xs">
      <MessageSquare className="w-3.5 h-3.5 text-blue-500 flex-shrink-0" />
      <span className="text-blue-700 font-medium">Session active</span>
      <span className="text-blue-500">— follow-up questions remember context</span>
      <button
        onClick={handleClear}
        disabled={clearing}
        className="ml-auto flex items-center gap-1 text-blue-400 hover:text-blue-700 transition-colors disabled:opacity-50"
        title="Clear session and start fresh"
      >
        {clearing
          ? <Loader className="w-3 h-3 animate-spin" />
          : <RefreshCw className="w-3 h-3" />}
        New session
      </button>
    </div>
  );
}
