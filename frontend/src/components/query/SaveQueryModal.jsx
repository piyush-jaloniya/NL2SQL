import { useState, useEffect, useRef } from 'react';
import { Bookmark, X, Loader } from 'lucide-react';
import { useSaveQuery } from '../../hooks/useHistory';

export default function SaveQueryModal({ item, onClose }) {
  const [name, setName] = useState('');
  const inputRef = useRef(null);
  const { mutate: save, isPending } = useSaveQuery();

  useEffect(() => {
    if (item) {
      setName(item.saved_name || item.natural_query?.slice(0, 80) || '');
      setTimeout(() => inputRef.current?.select(), 60);
    }
  }, [item]);

  if (!item) return null;

  const handleSave = () => {
    if (!name.trim()) return;
    save({ id: item.id, name: name.trim() }, { onSuccess: onClose });
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleSave();
    if (e.key === 'Escape') onClose();
  };

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={onClose}
      >
        {/* Modal */}
        <div
          className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6 fade-in"
          onClick={e => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-blue-100 flex items-center justify-center">
                <Bookmark className="w-4 h-4 text-blue-600" />
              </div>
              <h3 className="font-semibold text-slate-900">Save query</h3>
            </div>
            <button onClick={onClose} className="btn-icon p-1 text-slate-400">
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Query preview */}
          <div className="bg-slate-50 rounded-lg px-3 py-2.5 mb-4 border border-slate-100">
            <p className="text-xs text-slate-500 mb-1">Query</p>
            <p className="text-sm text-slate-700 truncate">{item.natural_query}</p>
          </div>

          {/* Name input */}
          <div className="mb-4">
            <label className="label">Bookmark name</label>
            <input
              ref={inputRef}
              type="text"
              className="input"
              value={name}
              onChange={e => setName(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Give this query a memorable name…"
              maxLength={120}
            />
            <p className="text-xs text-slate-400 mt-1">{name.length}/120 characters</p>
          </div>

          {/* Actions */}
          <div className="flex gap-2">
            <button
              onClick={handleSave}
              disabled={!name.trim() || isPending}
              className="btn btn-primary flex-1 justify-center"
            >
              {isPending ? <Loader className="w-4 h-4 animate-spin" /> : <Bookmark className="w-4 h-4" />}
              {isPending ? 'Saving…' : 'Save query'}
            </button>
            <button onClick={onClose} className="btn btn-ghost">
              Cancel
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
